import io
import datetime as dt

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    Image,
)

from app.core.config import settings
from app.models import Company, LorryReceipt

INDIAN_CURRENCY = "₹"


def _inr(value: float) -> str:
    return f"{INDIAN_CURRENCY}{value:,.2f}"


def _indian_date(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def _indian_datetime(dt_val: dt.datetime) -> str:
    return dt_val.strftime("%d/%m/%Y %I:%M %p")


def _logo_flowable(company: Company, max_width: float, max_height: float):
    if not company.logo_url:
        return ""
    try:
        img = Image(company.logo_url, width=max_width, height=max_height)
        img.drawHeight = max_height
        img.drawWidth = max_width
        return img
    except Exception:
        return ""


def generate_lr_pdf(lr: LorryReceipt, company: Company) -> bytes:
    buffer = io.BytesIO()

    def on_page(canvas, doc):
        canvas.saveState()
        # Footer
        canvas.setStrokeColor(colors.HexColor("#cccccc"))
        canvas.setLineWidth(0.5)
        canvas.line(20 * mm, 15 * mm, A4[0] - 20 * mm, 15 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(20 * mm, 10 * mm, f"{company.name} | LR No: {lr.lr_number} | Page {doc.page}")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, _indian_datetime(dt.datetime.now()))
        canvas.restoreState()

    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"LR {lr.lr_number}",
        author=company.name,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=on_page)])

    styles = getSampleStyleSheet()
    company_name_style = ParagraphStyle(
        "CompanyName", parent=styles["Heading1"], fontSize=16, leading=19, alignment=TA_CENTER, textColor=colors.HexColor("#1f2937"), spaceAfter=2
    )
    company_sub_style = ParagraphStyle(
        "CompanySub", parent=styles["Normal"], fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#4b5563"), spaceAfter=1
    )
    title_style = ParagraphStyle(
        "Title", parent=styles["Heading2"], fontSize=13, leading=16, alignment=TA_CENTER, textColor=colors.HexColor("#111827"), spaceBefore=4, spaceAfter=8
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Normal"], fontSize=9, leading=12, textColor=colors.white, alignment=TA_LEFT, spaceBefore=6, spaceAfter=3
    )
    field_label = ParagraphStyle(
        "FieldLabel", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#374151"), spaceAfter=1
    )
    field_value = ParagraphStyle(
        "FieldValue", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#111827"), spaceAfter=3
    )
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=colors.HexColor("#4b5563"))

    story = []

    # Header block
    header_rows = []
    logo = _logo_flowable(company, 26 * mm, 26 * mm)
    if logo:
        header_rows.append([logo, Paragraph(company.name, company_name_style), ""])
    else:
        header_rows.append(["", Paragraph(company.name, company_name_style), ""])
    header_rows.append(["", Paragraph(f"{company.address}<br/>{company.phone}<br/>GSTIN: {company.gstin or 'N/A'}", company_sub_style), ""])
    header_table = Table(header_rows, colWidths=[34 * mm, 110 * mm, 34 * mm])
    header_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#111827"), spaceBefore=4, spaceAfter=2))
    story.append(Paragraph("LORRY RECEIPT / GOODS RECEIPT", title_style))

    # LR meta info (two columns)
    meta_data = [
        [Paragraph("LR Number", field_label), Paragraph(f"<b>{lr.lr_number}</b>", field_value),
         Paragraph("Booking Date", field_label), Paragraph(_indian_date(lr.booking_date), field_value)],
        [Paragraph("Payment Type", field_label), Paragraph(lr.payment_type, field_value),
         Paragraph("GST Invoice No.", field_label), Paragraph(lr.gst_invoice_number or "—", field_value)],
        [Paragraph("E-Way Bill No.", field_label), Paragraph(lr.eway_bill_number or "—", field_value),
         Paragraph("GST Paid By", field_label), Paragraph(lr.gst_paid_by or "—", field_value)],
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 55 * mm, 30 * mm, 53 * mm])
    meta_table.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f3f4f6")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )
    story.append(meta_table)

    # Section helper
    def section(title: str):
        return Paragraph(f"&nbsp;&nbsp;{title.upper()}", section_style)

    def party_block(label, name, address, phone, gstin):
        return [
            section(label),
            Paragraph(f"<b>{name}</b>", field_value),
            Paragraph(address, field_value),
            Paragraph(f"Ph: {phone or '—'}", field_value),
            Paragraph(f"GSTIN: {gstin or '—'}", field_value),
        ]

    # Consignor / Consignee side by side
    consignor_block = party_block("Consignor (Sender)", lr.consignor_name, lr.consignor_address, lr.consignor_phone, lr.consignor_gstin)
    consignee_block = party_block("Consignee (Receiver)", lr.consignee_name, lr.consignee_address, lr.consignee_phone, lr.consignee_gstin)

    cc_data = [[consignor_block, consignee_block]]
    cc_table = Table(cc_data, colWidths=[doc.width / 2.0, doc.width / 2.0])
    cc_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(cc_table)

    # Shipment details
    shipment_rows = [
        [Paragraph("Origin", field_label), Paragraph(lr.origin, field_value),
         Paragraph("Destination", field_label), Paragraph(lr.destination, field_value)],
        [Paragraph("Vehicle Number", field_label), Paragraph(f"<b>{lr.vehicle_number or '—'}</b>", field_value),
         Paragraph("Packages", field_label), Paragraph(str(lr.packages_count), field_value)],
        [Paragraph("Driver Name", field_label), Paragraph(lr.driver_name or "—", field_value),
         Paragraph("Driver Phone", field_label), Paragraph(lr.driver_phone or "—", field_value)],
        [Paragraph("Goods Description", field_label), Paragraph(lr.goods_description, field_value),
         Paragraph("Actual Weight (kg)", field_label), Paragraph(f"{lr.actual_weight:,.2f}", field_value)],
        [Paragraph("Charged Weight (kg)", field_label), Paragraph(f"{lr.charged_weight:,.2f}" if lr.charged_weight else "—", field_value),
         Paragraph("Freight Amount", field_label), Paragraph(_inr(lr.freight_amount), field_value)],
        [Paragraph("Additional Charges", field_label), Paragraph(_inr(lr.additional_charges) if lr.additional_charges else "—", field_value),
         Paragraph("Declared Goods Value", field_label), Paragraph(_inr(lr.declared_goods_value) if lr.declared_goods_value is not None else "—", field_value)],
        [Paragraph("Total", field_label), Paragraph(_inr((lr.freight_amount or 0) + (lr.additional_charges or 0)), field_value),
         Paragraph("", field_label), Paragraph("", field_value)],
    ]
    shipment_table = Table(shipment_rows, colWidths=[30 * mm, 60 * mm, 30 * mm, 48 * mm])
    shipment_table.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f3f4f6")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )
    story.append(section("Shipment Details"))
    story.append(shipment_table)

    if lr.remarks:
        story.append(section("Remarks"))
        story.append(Paragraph(lr.remarks, field_value))

    # Terms and conditions
    story.append(section("Terms and Conditions"))
    terms_text = (company.terms_conditions or settings.DEFAULT_TERMS).replace("\n", "<br/>")
    story.append(Paragraph(terms_text, small))

    # Signature block
    story.append(Spacer(1, 8 * mm))
    sig_data = [
        [
            Paragraph("Consignor Signature", field_label),
            Paragraph("Consignee Signature", field_label),
            Paragraph("Authorised Signatory", field_label),
        ],
        [
            Paragraph("_______________________", field_value),
            Paragraph("_______________________", field_value),
            Paragraph("_______________________", field_value),
        ],
        [
            Paragraph("Name & Date", small),
            Paragraph("Name & Date", small),
            Paragraph("Name & Date", small),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[doc.width / 3.0] * 3)
    sig_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(sig_table)

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    return pdf
