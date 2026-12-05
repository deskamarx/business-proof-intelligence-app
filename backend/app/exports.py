"""Excel workbook generation.

Every export is a self-describing audit artefact: the first row names the
sheet, the second row carries machine-readable headers and data starts on the
third row.  Monetary values are written as numbers with their currency shown
in the number format, never as pre-formatted strings.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.money import from_minor
from app.models import (
    AuditLog, Conversation, ConversationMessage, Customer, Discrepancy,
    DocumentClassification, EvidenceFile, EvidenceLink, ExportHistory,
    IMEIRecord, ImportBatch, InventoryMovement, OCRResult, ProcessingJob,
    Product, Purchase, ReconciliationMatch, Sale, Supplier, Transaction,
    VerificationQueueItem,
)

MONEY_FORMAT = '#,##0.00 "BDT"'
MONEY_HEADERS = {
    "Unit Price", "Discount", "Total", "Unit Cost", "Amount", "Default Price",
    "Outstanding", "Receivables Verified", "Receivables Provisional",
    "Payables Verified", "Payables Provisional",
}
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14, color="1F4E78")


def _amount(minor: int | None) -> float | None:
    if minor is None:
        return None
    return round(float(from_minor(minor)), 2)


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _proof_map(session: Session, record_type: str, record_ids: list[int]) -> dict[int, str]:
    if not record_ids:
        return {}
    rows = session.execute(
        select(EvidenceLink.record_id, EvidenceFile.proof_id)
        .join(EvidenceFile, EvidenceLink.evidence_id == EvidenceFile.id)
        .where(
            EvidenceLink.record_type == record_type,
            EvidenceLink.record_id.in_(record_ids),
        )
        .order_by(EvidenceFile.proof_id)
    ).all()
    grouped: dict[int, list[str]] = defaultdict(list)
    for record_id, proof_id in rows:
        grouped[record_id].append(proof_id)
    return {record_id: ", ".join(proofs) for record_id, proofs in grouped.items()}


def _write_sheet(
    workbook: Workbook,
    title: str,
    headers: list[str],
    rows: list[list],
    *,
    money_headers: set[str] | None = None,
    text_headers: set[str] | None = None,
    widths: dict[str, int] | None = None,
):
    money_headers = money_headers or MONEY_HEADERS
    text_headers = text_headers or set()
    sheet = workbook.create_sheet(title=title)
    sheet["A1"] = title
    sheet["A1"].font = TITLE_FONT
    sheet["A1"].alignment = Alignment(vertical="center")
    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(row=2, column=column, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row_index, values in enumerate(rows, start=3):
        for column, value in enumerate(values, start=1):
            header = headers[column - 1]
            cell = sheet.cell(row=row_index, column=column, value=value)
            if header in money_headers and value is not None:
                cell.number_format = MONEY_FORMAT
            elif header in text_headers:
                cell.number_format = "@"
    sheet.freeze_panes = "A3"
    sheet.auto_filter.ref = f"A2:{get_column_letter(len(headers))}{max(2, len(rows) + 2)}"
    for column, header in enumerate(headers, start=1):
        width = (widths or {}).get(header, max(12, min(42, len(header) + 4)))
        sheet.column_dimensions[get_column_letter(column)].width = width
    return sheet


def _record_counts(session: Session) -> dict[str, int]:
    models = {
        "sales": Sale,
        "purchases": Purchase,
        "transactions": Transaction,
        "inventory": InventoryMovement,
        "imei": IMEIRecord,
        "customers": Customer,
        "suppliers": Supplier,
        "products": Product,
        "conversations": Conversation,
        "conversation_messages": ConversationMessage,
        "evidence": EvidenceFile,
        "import_batches": ImportBatch,
        "discrepancies": Discrepancy,
        "matches": ReconciliationMatch,
        "verification_queue": VerificationQueueItem,
        "audit_logs": AuditLog,
    }
    return {
        name: int(session.execute(select(func.count()).select_from(model)).scalar_one())
        for name, model in models.items()
    }


def _sales_rows(session: Session) -> list[list]:
    sales = session.execute(select(Sale).order_by(Sale.id)).scalars().all()
    proofs = _proof_map(session, "sale", [sale.id for sale in sales])
    return [
        [
            sale.id, sale.sale_code, _iso(sale.sale_date), sale.invoice_number,
            sale.customer_name, sale.product_text, sale.model, sale.variant,
            sale.quantity, _amount(sale.unit_price_minor), _amount(sale.discount_minor),
            _amount(sale.total_minor), sale.currency, sale.payment_status,
            sale.verification_status, sale.confidence, proofs.get(sale.id, ""),
        ]
        for sale in sales
    ]


def _purchase_rows(session: Session) -> list[list]:
    purchases = session.execute(select(Purchase).order_by(Purchase.id)).scalars().all()
    proofs = _proof_map(session, "purchase", [item.id for item in purchases])
    return [
        [
            item.id, item.purchase_code, _iso(item.purchase_date), item.invoice_number,
            item.supplier_name, item.product_text, item.model, item.quantity,
            _amount(item.unit_cost_minor), _amount(item.total_minor), item.currency,
            item.verification_status, item.confidence, proofs.get(item.id, ""),
        ]
        for item in purchases
    ]


def _transaction_rows(session: Session) -> list[list]:
    rows = session.execute(select(Transaction).order_by(Transaction.id)).scalars().all()
    proofs = _proof_map(session, "transaction", [item.id for item in rows])
    return [
        [
            item.id, item.txn_code, _iso(item.txn_date), item.txn_time, item.sender,
            item.receiver, _amount(item.amount_minor), item.currency, item.method,
            item.reference_number, item.account_description, item.txn_status,
            item.direction, item.verification_status, item.confidence,
            proofs.get(item.id, ""),
        ]
        for item in rows
    ]


def _inventory_rows(session: Session) -> list[list]:
    rows = session.execute(
        select(InventoryMovement).order_by(InventoryMovement.id)
    ).scalars().all()
    proofs = _proof_map(session, "inventory", [item.id for item in rows])
    return [
        [
            item.id, item.movement_code, item.product_text, item.brand, item.model,
            item.variant, item.color, item.quantity, item.stock_location,
            item.movement_type, _iso(item.movement_date), item.reference,
            item.verification_status, proofs.get(item.id, ""),
        ]
        for item in rows
    ]


def _imei_rows(session: Session) -> list[list]:
    rows = session.execute(select(IMEIRecord).order_by(IMEIRecord.id)).scalars().all()
    proofs = _proof_map(session, "imei", [item.id for item in rows])
    return [
        [
            item.id, item.imei_code, str(item.imei1) if item.imei1 else None,
            str(item.imei2) if item.imei2 else None, item.serial_number,
            item.product_model, item.invoice_reference, item.stock_status,
            item.checksum_valid, item.verification_status, item.confidence,
            proofs.get(item.id, ""), _iso(item.created_at),
        ]
        for item in rows
    ]


def _simple_rows(session: Session, model, columns: list[str]) -> list[list]:
    rows = session.execute(select(model).order_by(model.id)).scalars().all()
    output = []
    for item in rows:
        values = []
        for column in columns:
            if column in ("unit_price_minor", "unit_cost_minor", "total_minor",
                          "amount_minor", "default_price_minor"):
                values.append(_amount(getattr(item, column)))
            elif column.endswith("_at") or column.endswith("_date"):
                values.append(_iso(getattr(item, column)))
            else:
                values.append(getattr(item, column))
        output.append(values)
    return output


def _outstanding_rows(session: Session) -> list[list]:
    approved = session.execute(
        select(ReconciliationMatch).where(
            ReconciliationMatch.status == "approved",
            ReconciliationMatch.match_type == "payment_to_sale",
        )
    ).scalars().all()
    paid: dict[int, int] = defaultdict(int)
    for match in approved:
        txn = session.get(Transaction, match.left_id)
        if txn is not None and txn.amount_minor:
            paid[match.right_id] += int(txn.amount_minor)

    rows = []
    for sale in session.execute(select(Sale).order_by(Sale.id)).scalars():
        if sale.total_minor is None or sale.verification_status == "rejected":
            continue
        outstanding = max(int(sale.total_minor) - paid.get(sale.id, 0), 0)
        rows.append([
            sale.sale_code, sale.invoice_number, sale.customer_name,
            _amount(sale.total_minor), _amount(paid.get(sale.id, 0)),
            _amount(outstanding), sale.currency, sale.payment_status,
            sale.verification_status,
        ])
    return rows


def _duplicate_rows(session: Session) -> list[list]:
    rows = session.execute(
        select(EvidenceFile)
        .where(
            (EvidenceFile.is_exact_duplicate.is_(True))
            | (EvidenceFile.is_visual_duplicate.is_(True))
        )
        .order_by(EvidenceFile.id)
    ).scalars().all()
    originals = {
        item.id: item.proof_id
        for item in session.execute(
            select(EvidenceFile).where(
                EvidenceFile.id.in_([row.duplicate_of_id for row in rows if row.duplicate_of_id])
            )
        ).scalars()
    } if rows else {}
    return [
        [
            item.proof_id, item.original_filename,
            "exact" if item.is_exact_duplicate else "visual",
            originals.get(item.duplicate_of_id, ""), item.duplicate_distance,
            item.sha256, _iso(item.imported_at),
        ]
        for item in rows
    ]


def _discrepancy_rows(session: Session) -> list[list]:
    return _simple_rows(
        session, Discrepancy,
        ["id", "discrepancy_code", "discrepancy_type", "severity", "description",
         "record_type", "record_id", "status", "resolved_at", "created_at"],
    )


def _match_rows(session: Session) -> list[list]:
    return _simple_rows(
        session, ReconciliationMatch,
        ["id", "match_code", "match_type", "left_type", "left_id", "right_type",
         "right_id", "score", "status", "reviewed_by", "reviewed_at", "created_at"],
    )


def _queue_rows(session: Session) -> list[list]:
    return _simple_rows(
        session, VerificationQueueItem,
        ["id", "item_type", "item_id", "reason", "priority", "status",
         "assigned_to", "resolution_note", "resolved_at", "created_at"],
    )


def _evidence_rows(session: Session) -> list[list]:
    rows = session.execute(select(EvidenceFile).order_by(EvidenceFile.id)).scalars().all()
    output = []
    for item in rows:
        if item.stored_path:
            try:
                uri = Path(item.stored_path).resolve().as_uri()
            except ValueError:
                uri = ""
        else:
            uri = ""
        output.append([
            item.proof_id, item.original_filename, item.archive_name,
            item.internal_path, item.file_ext, item.file_size, item.width,
            item.height, item.status, item.ocr_status, item.verification_status,
            item.sha256, item.is_exact_duplicate, item.is_visual_duplicate,
            item.duplicate_of_id, _iso(item.imported_at), uri,
        ])
    return output


def generate_workbook(session: Session, filename: str | None = None) -> dict:
    """Build a multi-sheet Excel workbook and record it in ``export_history``."""
    settings.exports_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = Path(filename).name if filename else f"bpi_export_{stamp}.xlsx"
    if not safe_name.lower().endswith(".xlsx"):
        safe_name = f"{safe_name}.xlsx"
    target = settings.exports_dir / safe_name

    history = ExportHistory(
        filename=safe_name,
        path=str(target),
        status="running",
    )
    session.add(history)
    session.flush()

    workbook = Workbook()
    workbook.remove(workbook.active)

    _write_sheet(
        workbook, "Sales Register",
        ["Sale ID", "Sale Code", "Date", "Invoice No", "Customer", "Product",
         "Model", "Variant", "Qty", "Unit Price", "Discount", "Total",
         "Currency", "Payment Status", "Verification", "Confidence", "Proof IDs"],
        _sales_rows(session),
    )
    _write_sheet(
        workbook, "Purchase Register",
        ["Purchase ID", "Purchase Code", "Date", "Invoice No", "Supplier",
         "Product", "Model", "Qty", "Unit Cost", "Total", "Currency",
         "Verification", "Confidence", "Proof IDs"],
        _purchase_rows(session),
    )
    _write_sheet(
        workbook, "Transaction Ledger",
        ["Transaction ID", "Code", "Date", "Time", "Sender", "Receiver",
         "Amount", "Currency", "Method", "Reference", "Description", "Status",
         "Direction", "Verification", "Confidence", "Proof IDs"],
        _transaction_rows(session),
    )
    _write_sheet(
        workbook, "Inventory Master",
        ["Movement ID", "Code", "Product", "Brand", "Model", "Variant", "Color",
         "Qty", "Location", "Movement Type", "Date", "Reference",
         "Verification", "Proof IDs"],
        _inventory_rows(session),
    )
    _write_sheet(
        workbook, "IMEI Register",
        ["IMEI ID", "IMEI Code", "IMEI 1", "IMEI 2", "Serial", "Model",
         "Invoice Reference", "Stock Status", "Checksum", "Verification",
         "Confidence", "Proof IDs", "Created"],
        _imei_rows(session),
        text_headers={"IMEI 1", "IMEI 2", "Serial"},
    )
    _write_sheet(
        workbook, "Customer Database",
        ["ID", "Code", "Name", "Phone", "Address", "Business Identifier",
         "Verification", "Confidence", "Notes", "Created"],
        _simple_rows(
            session, Customer,
            ["id", "customer_code", "name", "phone", "address",
             "business_identifier", "verification_status", "confidence", "notes",
             "created_at"],
        ),
    )
    _write_sheet(
        workbook, "Supplier Database",
        ["ID", "Code", "Name", "Phone", "Address", "Business Identifier",
         "Verification", "Confidence", "Notes", "Created"],
        _simple_rows(
            session, Supplier,
            ["id", "supplier_code", "name", "phone", "address",
             "business_identifier", "verification_status", "confidence", "notes",
             "created_at"],
        ),
    )
    _write_sheet(
        workbook, "Conversation Records",
        ["ID", "Code", "Platform", "Participants", "Started", "Verification",
         "Confidence", "Notes", "Messages", "Created"],
        [
            [
                row.id, row.conversation_code, row.platform, row.participants_json,
                _iso(row.started_at), row.verification_status, row.confidence,
                row.notes,
                int(session.execute(
                    select(func.count()).select_from(ConversationMessage).where(
                        ConversationMessage.conversation_id == row.id
                    )
                ).scalar_one()),
                _iso(row.created_at),
            ]
            for row in session.execute(select(Conversation).order_by(Conversation.id)).scalars()
        ],
    )
    _write_sheet(
        workbook, "Outstanding Balances",
        ["Sale Code", "Invoice No", "Customer", "Total", "Paid", "Outstanding",
         "Currency", "Payment Status", "Verification"],
        _outstanding_rows(session),
    )
    _write_sheet(
        workbook, "Duplicate Records",
        ["Proof ID", "Filename", "Kind", "Duplicate Of", "Distance", "SHA-256",
         "Imported"],
        _duplicate_rows(session),
    )
    _write_sheet(
        workbook, "Discrepancy Report",
        ["ID", "Code", "Type", "Severity", "Description", "Record Type",
         "Record ID", "Status", "Resolved", "Created"],
        _discrepancy_rows(session),
    )
    _write_sheet(
        workbook, "Reconciliation Results",
        ["ID", "Code", "Type", "Left Type", "Left ID", "Right Type", "Right ID",
         "Score", "Status", "Reviewed By", "Reviewed", "Created"],
        _match_rows(session),
    )
    _write_sheet(
        workbook, "Verification Queue",
        ["ID", "Item Type", "Item ID", "Reason", "Priority", "Status",
         "Assigned To", "Resolution Note", "Resolved", "Created"],
        _queue_rows(session),
    )
    evidence_sheet = _write_sheet(
        workbook, "Evidence Index",
        ["Proof ID", "Filename", "Archive", "Internal Path", "File Type",
         "Size (bytes)", "Width", "Height", "Status", "OCR Status",
         "Verification", "SHA-256", "Exact Duplicate", "Visual Duplicate",
         "Duplicate Of", "Imported At", "File"],
        _evidence_rows(session),
    )
    for row in range(3, evidence_sheet.max_row + 1):
        cell = evidence_sheet.cell(row=row, column=17)
        if isinstance(cell.value, str) and cell.value.startswith("file://"):
            cell.hyperlink = cell.value
            cell.font = Font(color="0563C1", underline="single")

    by_status = dict(session.execute(
        select(EvidenceFile.status, func.count()).group_by(EvidenceFile.status)
    ).all())
    by_ocr = dict(session.execute(
        select(EvidenceFile.ocr_status, func.count()).group_by(EvidenceFile.ocr_status)
    ).all())
    jobs_by_status = dict(session.execute(
        select(ProcessingJob.status, func.count()).group_by(ProcessingJob.status)
    ).all())
    _write_sheet(
        workbook, "Processing Statistics",
        ["Metric", "Value"],
        [
            ["Evidence by status", json.dumps({k: int(v) for k, v in by_status.items()})],
            ["Evidence by OCR status", json.dumps({k: int(v) for k, v in by_ocr.items()})],
            ["Processing jobs by status",
             json.dumps({k: int(v) for k, v in jobs_by_status.items()})],
            ["OCR results", int(session.execute(
                select(func.count()).select_from(OCRResult)).scalar_one())],
            ["Classifications", int(session.execute(
                select(func.count()).select_from(DocumentClassification)).scalar_one())],
            ["Import batches", int(session.execute(
                select(func.count()).select_from(ImportBatch)).scalar_one())],
        ],
    )

    record_counts = _record_counts(session)
    _write_sheet(
        workbook, "Executive Dashboard",
        ["Metric", "Value"],
        [
            ["Evidence files", record_counts["evidence"]],
            ["Imports", record_counts["import_batches"]],
            ["Sales", record_counts["sales"]],
            ["Purchases", record_counts["purchases"]],
            ["Transactions", record_counts["transactions"]],
            ["IMEI records", record_counts["imei"]],
            ["Customers", record_counts["customers"]],
            ["Suppliers", record_counts["suppliers"]],
            ["Products", record_counts["products"]],
            ["Open discrepancies", int(session.execute(
                select(func.count()).select_from(Discrepancy).where(
                    Discrepancy.status == "open"
                )
            ).scalar_one())],
            ["Proposed matches", int(session.execute(
                select(func.count()).select_from(ReconciliationMatch).where(
                    ReconciliationMatch.status == "proposed"
                )
            ).scalar_one())],
            ["Pending verification", int(session.execute(
                select(func.count()).select_from(VerificationQueueItem).where(
                    VerificationQueueItem.status == "pending"
                )
            ).scalar_one())],
        ],
    )
    _write_sheet(
        workbook, "Product Catalogue",
        ["ID", "Code", "Name", "Brand", "Model", "Variant", "Color", "Category",
         "Default Price", "Currency", "Verification", "Created"],
        _simple_rows(
            session, Product,
            ["id", "product_code", "name", "brand", "model", "variant", "color",
             "category", "default_price_minor", "currency", "verification_status",
             "created_at"],
        ),
    )
    _write_sheet(
        workbook, "Audit Trail",
        ["ID", "When", "Actor", "Action", "Entity Type", "Entity ID", "Before",
         "After", "IP Address"],
        _simple_rows(
            session, AuditLog,
            ["id", "created_at", "actor", "action", "entity_type", "entity_id",
             "before_json", "after_json", "ip_address"],
        ),
    )

    manifest_rows = []
    for sheet_name in workbook.sheetnames:
        sheet = workbook[sheet_name]
        data_rows = max(0, sheet.max_row - 2)
        manifest_rows.append([sheet_name, f"Rows: {sheet_name}", data_rows])
    manifest_rows.append([
        "Integrity note",
        "Original evidence is immutable. Proof IDs are permanent and every "
        "structured record links back to its source evidence.",
        "",
    ])
    manifest_rows.append([
        "Generated at", datetime.now(timezone.utc).isoformat(), "",
    ])
    _write_sheet(
        workbook, "Export Manifest",
        ["Sheet", "Contents", "Data rows"],
        manifest_rows,
    )

    workbook.save(target)

    sheet_counts = {
        sheet_name: max(0, workbook[sheet_name].max_row - 2)
        for sheet_name in workbook.sheetnames
    }
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "filename": safe_name,
        "sheets": list(workbook.sheetnames),
        "sheet_counts": sheet_counts,
        "record_counts": record_counts,
        "integrity_note": (
            "Original evidence is immutable; exports are derived artefacts."
        ),
    }

    history.status = "completed"
    history.file_size = target.stat().st_size
    history.sheet_counts_json = json.dumps(sheet_counts, ensure_ascii=False)
    history.record_counts_json = json.dumps(record_counts, ensure_ascii=False)
    history.manifest_json = json.dumps(manifest, ensure_ascii=False)
    history.completed_at = datetime.now(timezone.utc)
    session.flush()

    return {
        "id": history.id,
        "filename": safe_name,
        "path": str(target),
        "status": history.status,
        "size_bytes": history.file_size,
        "sheet_counts": sheet_counts,
        "record_counts": record_counts,
        "manifest": manifest,
    }
