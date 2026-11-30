# InstaPay Receipt OCR Service

An independent FastAPI service that recognizes Arabic/English receipt text and returns conservative candidate transaction fields. It does **not** verify receipt authenticity, confirm that a transfer occurred, or match transactions.

## OCR engine

This service uses PaddleOCR with the Arabic language model. PaddleOCR includes text detection, multilingual text recognition and line-orientation support; Arabic mode is the selected recognition model for mixed Arabic/Latin receipts. It is CPU-configured for local Windows use. The project keeps recognition behind an adapter so the application can expose OCR lines and engine scores without coupling extraction to PaddleOCR's response format.

oneDNN acceleration is disabled by default (`OCR_ENABLE_MKLDNN=false`) because PaddlePaddle 3.3.1 CPU inference can fail in its oneDNN path on some PaddleX models. Set it to `true` only if you have verified that the installed PaddlePaddle/PaddleX combination works on your machine; disabling it may reduce CPU throughput.

Recognition quality depends on the provided image and model. No real InstaPay receipt samples were available during development, so accuracy has not been validated against real receipts. Field confidence values are only the OCR engine's reported line scores; they are not transaction or authenticity confidence.

## Requirements

- 64-bit Windows
- Python 3.11 or newer
- Internet access on first OCR startup to download PaddleOCR models

The pinned PaddlePaddle release publishes Windows wheels for Python 3.11–3.13. PaddleOCR/PaddleX dependency compatibility can change; if installation reports an unsupported Python release, use Python 3.11 or 3.12 first.

## Run locally on Windows

From PowerShell in this project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again.

PaddleOCR downloads its recognition/detection model files on the first request. Ensure that the machine can reach the model download hosts. Models are cached by PaddleX under the user cache directory; model initialization is lazy, so the API can start before that initial download.

Start the service:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [http://localhost:8000](http://localhost:8000) or Swagger UI at [http://localhost:8000/docs](http://localhost:8000/docs). Expand `POST /api/v1/ocr/receipts`, select **Try it out**, choose an image for the `receipt` field, then click **Execute**. The first request may take longer while models are downloaded and initialized.

Configuration is read from `.env`; see [.env.example](.env.example). The default upload size limit is 10 MiB and the decoded image limit is 20 megapixels. Supported decoded formats are JPEG, PNG, WEBP, and BMP.

## Batch test local images

With the service running, install dependencies as above and run:

```powershell
python scripts\batch_ocr.py .\path\to\receipt1.png .\path\to\receipt2.jpg
```

PowerShell wildcard example:

```powershell
python scripts\batch_ocr.py ".\receipts\*.png"
```

The script prints the HTTP status and JSON for each image. Do not use actual customer receipts in public logs or commit them to this repository.

## API

### Request

`POST /api/v1/ocr/receipts` as `multipart/form-data` with one required file field named `receipt`.

Example PowerShell request:

```powershell
curl.exe -X POST "http://localhost:8000/api/v1/ocr/receipts" -F "receipt=@C:\path\to\receipt.png"
```

Example **shape only** (values are illustrative, not generated defaults):

```json
{
  "success": true,
  "data": {
    "referenceNumber": null,
    "amount": null,
    "currency": null,
    "transactionDate": null,
    "transactionTime": null,
    "senderName": null,
    "senderIdentifier": null,
    "receiverName": null,
    "receiverIdentifier": null,
    "transactionStatus": null,
    "transactionType": null
  },
  "confidence": {},
  "rawText": [],
  "warnings": ["No text was detected in the image."]
}
```

Fields remain `null` when no confident unique candidate is found. `rawText` preserves the recognized lines in the engine's returned order. Multiple distinct candidate values leave the corresponding field `null` and add a warning. A status label is only extracted text and never proof of payment.

Expected error response:

```json
{
  "success": false,
  "error": {
    "code": "invalid_image",
    "message": "The uploaded file is not a readable image."
  }
}
```

HTTP errors include 400 for missing/invalid images, 413 for size limits, 415 for unsupported decoded formats, 422 for invalid request structure, and 503 when OCR initialization or recognition fails.

## Tests

```powershell
pip install -r requirements-dev.txt
pytest -q
```

Unit tests exercise normalization and extraction behavior, and use synthetic generated PNGs plus a stub engine for API validation. They do not measure OCR accuracy on real receipt screenshots.

## Limitations and next improvements

- Extraction is label-driven and deliberately conservative; unfamiliar layouts and OCR label errors can leave fields empty.
- Ambiguous dates such as `05/06/2026` are not guessed as day-first or month-first.
- Arabic language model selection prioritizes Arabic text; receipts with substantial English-only regions may benefit from testing a second model and comparing line-level results.
- Current sender/receiver extraction is basic and may need layout-aware pairing with anonymized real samples.
- For better accuracy, collect consented/anonymized examples across devices, languages, and image quality; annotate fields; then add regression fixtures and tune label vocabularies and confidence thresholds against a held-out set.
- Status/type recognition reflects printed text only; downstream payment verification is intentionally out of scope.
