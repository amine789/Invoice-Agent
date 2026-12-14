

def read_sroie(right):
    return {
        "total": right.get("total"),
        "date": right.get("date"),
        "company": right.get("company"),
        "address": right.get("address"),
    }


def read_invoices(right):
    flat = {**right, **right.get("header", {}), **right.get("summary", {})}
    return {
        "total": flat.get("total_gross_worth"),
        "net amount": flat.get("total_net_worth"),
        "tax": flat.get("total_vat"),
        "date": flat.get("invoice_date"),
        "invoice number": flat.get("invoice_no"),
        "seller": flat.get("seller"),
        "tax id": flat.get("seller_tax_id"),
        "iban": flat.get("iban"),
    }


def read_cord(right):
    return {"total": right.get("total", {}).get("total_price")}


DATASETS = {
    "sroie": ("podbilabs/sroie-donut", read_sroie),
    "invoices": ("katanaml-org/invoices-donut-data-v1", read_invoices),
    "cord": ("naver-clova-ix/cord-v2", read_cord),
}