# Data

`greenhouse fetch` downloads `criteo_attribution_dataset.tsv.gz` (653 MB) here from [Hugging Face](https://huggingface.co/datasets/criteo/criteo-attribution-dataset) and checks its SHA-256 fingerprint against `config.yml`. `greenhouse run` then writes a smaller working copy, `ads.parquet`.

Neither file is stored in this repository. Criteo publishes the data under CC BY-NC-SA 4.0: free to use with credit, not for commercial use, and anything made from it keeps the same licence. The log uses random numbers in place of people and campaigns.
