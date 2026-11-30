from pydantic import BaseModel, ConfigDict, Field


class ReceiptData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    reference_number: str | None = Field(default=None, alias="referenceNumber")
    amount: float | None = None
    currency: str | None = None
    transaction_date: str | None = Field(default=None, alias="transactionDate")
    transaction_time: str | None = Field(default=None, alias="transactionTime")
    sender_name: str | None = Field(default=None, alias="senderName")
    sender_identifier: str | None = Field(default=None, alias="senderIdentifier")
    receiver_name: str | None = Field(default=None, alias="receiverName")
    receiver_identifier: str | None = Field(default=None, alias="receiverIdentifier")
    transaction_status: str | None = Field(default=None, alias="transactionStatus")
    transaction_type: str | None = Field(default=None, alias="transactionType")


class ReceiptOCRResponse(BaseModel):
    success: bool
    data: ReceiptData
    confidence: dict[str, float]
    raw_text: list[str] = Field(alias="rawText")
    warnings: list[str]

    model_config = ConfigDict(populate_by_name=True)


class ErrorResponse(BaseModel):
    success: bool = False
    error: dict[str, str]
