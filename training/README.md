# Training our own model

**Framework: PyTorch.** It has ready pretrained MobileNet and EfficientNet models and works on Google Colab without setup.
It exports to ONNX, so the FastAPI server can run the model without installing PyTorch.

**Status:** the scripts work, but there is no trained model for farmers yet. No accuracy has been
measured. First we need photos from KP fields: see [DATA_PLAN.md](DATA_PLAN.md) and
[FIELD_PHOTO_GUIDE.md](FIELD_PHOTO_GUIDE.md).

## The steps

| Step | Script | What it does |
|---|---|---|
| 1 | `prepare_data.py` | Removes bad photos and copies. Splits by farm and plant |
| 2 | `train.py` | Trains the model |
| 3 | `evaluate.py` | Sets the "uncertain" limit and writes the report |
| 4 | `export.py` | Saves the model for the server and for a future phone version |
| 5 | `compare_with_api.py` | Compares with the vision API (costs money) |
| 6 | `release_check.py` | Decides which crops may be switched on |

## Google Colab (easiest, free GPU)

1. Open <https://colab.research.google.com>, choose **File > Upload notebook**, and upload
   `training/CropDoctor_Training_Colab.ipynb`.
2. Choose **Runtime > Change runtime type > GPU**.
3. Write the address of your GitHub repo in the first code cell.
4. Run the cells from top to bottom. Results are saved in your Google Drive.

## Your own computer

Training without a graphics card (GPU) works but is slow. Run all commands in the main project
folder, not in `training/`.

```bash
python -m venv .venv-training
source .venv-training/bin/activate        # Windows: .venv-training\Scripts\activate
pip install -r training/requirements.txt
python -m pytest training/tests
```

Practice with public lab photos (a big download):

```bash
git clone --depth 1 https://github.com/spMohanty/PlantVillage-Dataset ../plantvillage
python -m training.plantvillage_manifest --repo ../plantvillage --out training/data/manifest.csv --crops tomato potato --limit 300
```

(Create the folder `training/data` first.) Then open `training/config.yaml` and set `images` to
`../plantvillage/raw/color`, and run:

```bash
python -m training.prepare_data --manifest training/data/manifest.csv --images ../plantvillage/raw/color --out training/data
python -m training.train --config training/config.yaml
python -m training.evaluate --run training/runs/first
python -m training.export --run training/runs/first --out training/exports/first
python -m training.release_check --run training/runs/first --model training/exports/first
```

Read `training/runs/first/report.md`. The last command must say REFUSED for every crop: there are
no KP field photos and nobody has approved anything. That is correct.

Compare with the vision API, only when you have KP field photos:

```bash
python -m training.compare_with_api --run training/runs/first --model training/exports/first --limit 50
```

This sends nothing. It shows the number of calls. Add `--yes` to start. **Calls can cost money**, and
the photos are sent to the API company, so the farmers must have agreed to that.

## The manifest (list of photos)

A CSV file, one line per photo. You can make it in Excel or Google Sheets.

```csv
path,crop,label,source,location_id,plant_id,setting
swat/img_001.jpg,tomato,tomato_early_blight,kp_field,SWAT-F03,SWAT-F03-P12,field
swat/img_002.jpg,tomato,tomato_healthy,kp_field,SWAT-F03,SWAT-F03-P13,field
swat/img_003.jpg,tomato,unknown,kp_field,SWAT-F04,SWAT-F04-P01,field
misc/hand.jpg,other,unknown,kp_field,PESH-F01,PESH-F01-X1,field
```

- `label` is the id from `data/diseases.json`, or `<crop>_healthy`, or `unknown`.
- `unknown` means: a disease that is not in our list, insect damage, another plant, or no plant.
  Without these photos the model gives a disease name to everything.
- `source` must be `kp_field` for your own photos from KP farms. Only these photos can release a crop.
- `plant_id` must be unique in the whole file. All photos of one farm stay in one set.

If a class is too small, `prepare_data.py` stops. Collect more photos, or add `--drop-small`. Then
these photos are used as `unknown`: the model learns to refuse them, but it can never name that disease.

## Where the results are

- `training/data/`: `splits.csv`, `removed.csv` (look at it: were the right photos removed?),
  `prepare_report.json`
- `training/runs/<name>/`: `best.pt`, `config.yaml`, `metrics.csv`, `report.md`, `comparison.json`
- `training/exports/<name>/`: `model.onnx`, `model.ort`, `model.json`, `release.json`

These folders are in `.gitignore`. Keep a copy in Google Drive. With the same photos, settings and seed
you get very similar results, but on a GPU not exactly the same numbers.

Use the test photos only for the final check. If you change settings again and again until the test
result looks good, the result is no longer honest. Use the validation score in `metrics.csv` for that.

## Switching a crop on

1. Read `report.md` together with the agronomist, mainly the part "Field photos from KP".
2. Agree on the minimums in `release_rules.yaml`. The numbers there are only suggestions.
3. Fill in the approval for the crop, with the `version` from `model.json`.
4. Run `release_check.py` again. It writes `release.json`. A crop that misses one minimum stays off.

## Using the model in the backend

```python
from training.local_model import LocalModel

model = LocalModel("training/exports/first")   # once, when the server starts
if crop in model.released_crops:
    result = model.diagnose(image, crop)       # the same Diagnosis as core.diagnosis.diagnose
else:
    result = diagnosis.diagnose(image, crop)   # the vision API, as before
```

The server needs `onnxruntime` in its requirements, and the files `training/__init__.py`,
`training/common.py`, `training/local_model.py`, plus the export folder.

Differences from the vision API:
- `severity` is always `unknown` and `visible_signs` is empty.
- `crop_mismatch` is possible only for crops that the model was trained on.
- It never says `not_a_plant`. Such photos should become `uncertain`.

## Phone version (future)

`model.ort` is for ONNX Runtime Mobile. `export.py` checks on your computer that it gives the same
numbers as the PyTorch model. It has not been tested on a phone. Check the current Flutter package
for ONNX Runtime on <https://pub.dev> before you start. The app must also prepare the photo as in
`preprocess()` in `common.py`, and use the same limits and release rules.
