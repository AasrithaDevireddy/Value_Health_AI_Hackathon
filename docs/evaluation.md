# Evaluation

Run `python scripts/evaluate.py`. It reports decision accuracy, exact decision-plus-rule accuracy and confusion counts on the development set. Labels are synthetic outputs of the same explicit policy oracle; the score is a consistency check, not independent generalisation evidence. Keep `private_test_labels.csv` local and never use it to tune the system. Document observed errors rather than fabricating performance.
