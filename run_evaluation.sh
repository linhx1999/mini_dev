# DO NOT CHANGE THIS
# db_root_path='../sqlite/dev_databases/'
db_root_path='../datasets/bird/minidev/dev_databases/'
num_cpus=16
meta_time_out=30.0
# DO NOT CHANGE THIS

# ************************* #
# predicted_sql_path='../sql_result/predict_mini_dev_gpt-4-32k_cot_SQLite.json' # Replace with your predict sql json path
# predicted_sql_path='../sql_result/predict_mini_dev_gpt-4-32k_cot_PostgreSQL.json' # Replace with your predict sql json path
# predicted_sql_path='../sql_result/predict_mini_dev_gpt-4-32k_cot_MySQL.json' # Replace with your predict sql json path

# predicted_sql_path='exp_result/direct_bird_minidev_Qwen3-8B_with_evidence_temp0.6_run01/predict_mini_dev_Qwen3-8B_SQLite.json'
# predicted_sql_path='exp_result/direct_bird_minidev_Qwen3-8B_with_evidence_temp0.6_run02/predict_mini_dev_Qwen3-8B_SQLite.json'
# predicted_sql_path='exp_result/direct_bird_minidev_Qwen3-8B_with_evidence_temp0.6_run03/predict_mini_dev_Qwen3-8B_SQLite.json'
# predicted_sql_path='exp_result/direct_bird_minidev_Qwen3-8B_with_evidence_temp0.6_run04/predict_mini_dev_Qwen3-8B_SQLite.json'
# predicted_sql_path='exp_result/direct_bird_minidev_Qwen3-8B_with_evidence_temp0.6_run05/predict_mini_dev_Qwen3-8B_SQLite.json'
# predicted_sql_path='/root/autodl-tmp/workspace/master_thesis/AutoLink/outputs/autolink_bird_MINIDEV_Qwen3-8B_main_temp0.6_run01/predict_dev.json'
# predicted_sql_path='/root/autodl-tmp/workspace/master_thesis/AutoLink/outputs/autolink_bird_minidev_Qwen3-8B_main_temp0.6_run01/predict_dev.json'
# predicted_sql_path='/root/autodl-tmp/workspace/master_thesis/AutoLink/outputs/autolink_bird_minidev_Qwen3-8B_main_temp0.6_run02/predict_dev.json'

sql_dialect="SQLite" # ONLY Modify this
# sql_dialect="PostgreSQL" # ONLY Modify this
# sql_dialect="MySQL" # ONLY Modify this
# ************************* #

# DO NOT CHANGE THIS
# Name the evaluation log after the folder containing the predictions.
prediction_dir=$(dirname -- "$predicted_sql_path")
experiment_name=$(basename -- "$(realpath -m -- "$prediction_dir")")
output_log_path="./eval_result/${experiment_name}.txt"
mkdir -p -- "$(dirname -- "$output_log_path")"

case $sql_dialect in
  "SQLite")
    # diff_json_path="../sqlite/mini_dev_sqlite.jsonl"
    diff_json_path="../datasets/bird/minidev/mini_dev_sqlite.jsonl"
    # ground_truth_path="../sqlite/mini_dev_sqlite_gold.sql"
    ground_truth_path="../datasets/bird/minidev/mini_dev_sqlite_gold.sql"
    ;;
  "PostgreSQL")
    diff_json_path="../postgresql/mini_dev_postgresql.jsonl"
    ground_truth_path="../postgresql/mini_dev_postgresql_gold.sql"
    ;;
  "MySQL")
    diff_json_path="../mysql/mini_dev_mysql.jsonl"
    ground_truth_path="../mysql/mini_dev_mysql_gold.sql"
    ;;
  *)
    echo "Invalid SQL dialect: $sql_dialect"
    exit 1
    ;;
esac
# DO NOT CHANGE THIS

# Output the set paths
echo "Differential JSON Path: $diff_json_path"
echo "Ground Truth Path: $ground_truth_path"




echo "starting to compare with knowledge for ex, sql_dialect: ${sql_dialect}"
# python3 -u ./evaluation_ex.py --db_root_path ${db_root_path} --predicted_sql_path "$predicted_sql_path"  \
python3 -u ./evaluation/evaluation_ex.py --db_root_path ${db_root_path} --predicted_sql_path "$predicted_sql_path"  \
--ground_truth_path ${ground_truth_path} --num_cpus ${num_cpus} --output_log_path "$output_log_path" \
--diff_json_path ${diff_json_path} --meta_time_out ${meta_time_out}  --sql_dialect ${sql_dialect}



# echo "starting to compare with knowledge for R-VES, sql_dialect: ${sql_dialect}"
# python3 -u ./evaluation_ves.py --db_root_path ${db_root_path} --predicted_sql_path "$predicted_sql_path"  \
# python3 -u ./evaluation/evaluation_ves.py --db_root_path ${db_root_path} --predicted_sql_path "$predicted_sql_path"  \
# --ground_truth_path ${ground_truth_path} --num_cpus ${num_cpus}  --output_log_path "$output_log_path" \
# --diff_json_path ${diff_json_path} --meta_time_out ${meta_time_out}  --sql_dialect ${sql_dialect}


# echo "starting to compare with knowledge for soft-f1, sql_dialect: ${sql_dialect}"
# python3 -u ./evaluation/evaluation_f1.py --db_root_path ${db_root_path} --predicted_sql_path "$predicted_sql_path"  \
# --ground_truth_path ${ground_truth_path} --num_cpus ${num_cpus}  --output_log_path "$output_log_path" \
# --diff_json_path ${diff_json_path} --meta_time_out ${meta_time_out}   --sql_dialect ${sql_dialect}