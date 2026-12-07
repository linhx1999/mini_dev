#!/usr/bin/env python3
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from openai import AzureOpenAI, OpenAI
from tqdm import tqdm
import time
from concurrent.futures import ThreadPoolExecutor
import concurrent.futures

from prompt import generate_combined_prompts_one


"""openai configure"""
api_version = "2024-02-01"
api_base = "https://gcrendpoint.azurewebsites.net"


def new_directory(path):
    if not os.path.exists(path):
        os.makedirs(path)


def connect_gpt(engine, prompt, max_tokens, temperature, stop, client, log_attempt, context):
    instruct = engine == "gpt-35-turbo-instruct"
    params = dict(model="gpt-3.5-turbo-instruct" if instruct else engine,
                  max_tokens=max_tokens, temperature=temperature, stop=stop)
    if instruct:
        params["prompt"] = prompt
        create = client.completions.create
    else:
        params["messages"] = [{"role": "user", "content": prompt}]
        create = client.chat.completions.create

    for attempt in range(1, 11):
        time.sleep(2)
        record = dict(context, attempt=attempt, request=params,
                      started_at=datetime.now(timezone.utc).isoformat(), usage=None)
        started = time.monotonic()
        try:
            response = create(**params)
            choice = response.choices[0]
            result = choice.text if instruct else choice.message.content
            record.update(status="success", response_id=response.id,
                          response=choice.model_dump(exclude_none=True),
                          usage=response.usage.model_dump(exclude_none=True) if response.usage else None)
        except Exception as exc:
            result = f"error:{exc}"
            record.update(status="error", error_type=type(exc).__name__,
                          error=str(exc), status_code=getattr(exc, "status_code", None))
        record["latency_seconds"] = round(time.monotonic() - started, 4)
        log_attempt(record)
        if record["status"] == "success":
            return result
        print(result)
        time.sleep(4)
    return result


def decouple_question_schema(datasets, db_root_path):
    question_list = []
    db_path_list = []
    knowledge_list = []
    for i, data in enumerate(datasets):
        question_list.append(data["question"])
        cur_db_path = os.path.join(db_root_path, data["db_id"], data["db_id"] + ".sqlite")
        db_path_list.append(cur_db_path)
        knowledge_list.append(data["evidence"])

    return question_list, db_path_list, knowledge_list


def generate_sql_file(sql_lst, output_path=None):
    """
    Function to save the SQL results to a file.
    """
    sql_lst.sort(key=lambda x: x[1])
    result = {}
    for i, (sql, _) in enumerate(sql_lst):
        result[i] = sql

    if output_path:
        directory_path = os.path.dirname(output_path)
        new_directory(directory_path)
        json.dump(result, open(output_path, "w"), indent=4)

    return result


def init_client(api_key, api_version, engine, base_url=None):
    """
    Initialize the client for the selected endpoint.
    """
    if base_url:
        from openai import DefaultHttpxClient

        return OpenAI(api_key=api_key, base_url=base_url, max_retries=0,
                      http_client=DefaultHttpxClient(trust_env=False))
    return AzureOpenAI(
        max_retries=0,
        api_key=api_key,
        api_version=api_version,
        base_url=f"{api_base}/openai/deployments/{engine}",
    )


def post_process_response(response, db_path):
    sql = response if isinstance(response, str) else response.choices[0].message.content
    db_id = db_path.split("/")[-1].split(".sqlite")[0]
    sql = f"{sql}\t----- bird -----\t{db_id}"
    return sql


def worker_function(question_data, max_tokens, temperature, stop, log_attempt):
    """
    Function to process each question, set up the client,
    generate the prompt, and collect the GPT response.
    """
    prompt, engine, client, db_path, question, i = question_data
    context = dict(question_index=i, db_id=Path(db_path).stem, question=question)
    response = connect_gpt(engine, prompt, max_tokens, temperature, stop, client, log_attempt, context)
    sql = post_process_response(response, db_path)
    print(f"Processed {i}th question: {question}")
    return sql, i


def collect_response_from_gpt(
    db_path_list,
    question_list,
    api_key,
    engine,
    sql_dialect,
    num_threads=3,
    knowledge_list=None,
    base_url=None,
    max_tokens=512,
    temperature=0.0,
    *,
    log_attempt,
):
    """
    Collect responses from GPT using multiple threads.
    """
    client = init_client(api_key, api_version, engine, base_url)
    stop = None if base_url else ["--", "\n\n", ";", "#"]

    tasks = [
        (
            generate_combined_prompts_one(
                db_path=db_path_list[i],
                question=question_list[i],
                sql_dialect=sql_dialect,
                knowledge=knowledge_list[i] if knowledge_list is not None else None,
            ),
            engine,
            client,
            db_path_list[i],
            question_list[i],
            i,
        )
        for i in range(len(question_list))
    ]
    responses = []
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        future_to_task = {
            executor.submit(worker_function, task, max_tokens, temperature, stop, log_attempt): task
            for task in tasks
        }
        for future in tqdm(
            concurrent.futures.as_completed(future_to_task), total=len(tasks)
        ):
            responses.append(future.result())
    return responses


if __name__ == "__main__":
    args_parser = argparse.ArgumentParser()
    args_parser.add_argument("--eval_path", type=str, default="")
    args_parser.add_argument("--mode", type=str, default="dev")
    args_parser.add_argument("--test_path", type=str, default="")
    args_parser.add_argument("--use_knowledge", type=str.capitalize, choices=("True", "False"), default="False")
    args_parser.add_argument("--db_root_path", type=str, default="")
    args_parser.add_argument("--api_key", type=str, required=True)
    args_parser.add_argument(
        "--engine", type=str, required=True, default="code-davinci-002"
    )
    args_parser.add_argument("--model_tag", help="Model label for the output directory")
    args_parser.add_argument("--run_id", default="run01")
    args_parser.add_argument("--run_tag", help="Directory suffix (default: <with_evidence|no_evidence>_temp<TEMPERATURE>_<RUN_ID>)")
    args_parser.add_argument("--data_output_path", type=str)
    args_parser.add_argument("--chain_of_thought", type=str)
    args_parser.add_argument("--num_processes", type=int, default=3)
    args_parser.add_argument("--sql_dialect", type=str, default="SQLite")
    args_parser.add_argument("--api_base", help="OpenAI-compatible API base URL")
    args_parser.add_argument("--max_tokens", type=int, default=512)
    args_parser.add_argument("--temperature", type=float, default=0.0)
    args = args_parser.parse_args()
    args.model_tag = args.model_tag or args.engine.replace("/", "_")
    temperature = str(args.temperature).removesuffix(".0")
    evidence_tag = "with_evidence" if args.use_knowledge == "True" else "no_evidence"
    args.run_tag = args.run_tag or f"{evidence_tag}_temp{temperature}_{args.run_id}"
    if args.data_output_path is None:
        dataset_tag = "minidev" if args.mode == "mini_dev" else args.mode
        args.data_output_path = os.path.join(
            "exp_result", f"direct_bird_{dataset_tag}_{args.model_tag}_{args.run_tag}"
        )
    print(f"Output directory: {args.data_output_path}")

    eval_data = json.load(open(args.eval_path, "r"))

    question_list, db_path_list, knowledge_list = decouple_question_schema(
        datasets=eval_data, db_root_path=args.db_root_path
    )
    assert len(question_list) == len(db_path_list) == len(knowledge_list)

    output_dir = Path(args.data_output_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    config = {key: value for key, value in vars(args).items() if key != "api_key"}
    run_number = 1
    while True:
        suffix = "" if run_number == 1 else f"_{run_number}"
        config_path = output_dir / f"run_config{suffix}.json"
        log_path = output_dir / f"requests{suffix}.jsonl"
        if not log_path.exists():
            try:
                config_file = config_path.open("x", encoding="utf-8")
                break
            except FileExistsError:
                pass
        run_number += 1
    with config_file:
        config.update(started_at=datetime.now(timezone.utc).isoformat(),
                      working_directory=os.getcwd(), question_count=len(eval_data),
                      request_log=log_path.name)
        json.dump(config, config_file, ensure_ascii=False, indent=2)
        config_file.write("\n")
    print(f"Run configuration: {config_path}")
    print(f"Request log: {log_path}")
    lock = Lock()
    with log_path.open("x", encoding="utf-8") as log_file:
        def log_attempt(record):
            line = json.dumps(record, ensure_ascii=False)
            with lock:
                log_file.write(line + "\n")
                log_file.flush()

        responses = collect_response_from_gpt(
            db_path_list, question_list, args.api_key, args.engine, args.sql_dialect,
            args.num_processes, knowledge_list if args.use_knowledge == "True" else None,
            base_url=args.api_base, max_tokens=args.max_tokens, temperature=args.temperature,
            log_attempt=log_attempt,
        )

    suffix = "_cot" if args.chain_of_thought == "True" else ""
    filename = f"predict_{args.mode}_{os.path.basename(args.engine)}{suffix}_{args.sql_dialect}.json"
    output_name = os.path.join(args.data_output_path, filename)
    generate_sql_file(sql_lst=responses, output_path=output_name)

    print(
        "successfully collect results from {} for {} evaluation; SQL dialect {} Use knowledge: {}; Use COT: {}".format(
            args.engine,
            args.mode,
            args.sql_dialect,
            args.use_knowledge,
            args.chain_of_thought,
        )
    )
