#!/usr/bin/env bash
set -euo pipefail
export OMP_THREAD_LIMIT=2
cd "$1"
model_config=$2
combine_tessdata -e kan.traineddata base.lstm
for image in line*.tif; do
  tesseract "$image" "${image%.tif}" --tessdata-dir . -l kan --psm 7 "$model_config"
done
printf '%s\n' line*.lstmf > list.txt
lstmtraining --continue_from base.lstm --traineddata kan.traineddata --train_listfile list.txt --model_output candidate --learning_rate 0.0001 --max_iterations 120 --target_error_rate 0 --sequential_training
lstmtraining --stop_training --continue_from candidate_checkpoint --traineddata kan.traineddata --model_output fitted.traineddata
