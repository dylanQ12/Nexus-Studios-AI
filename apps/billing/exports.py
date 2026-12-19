import csv
from io import BytesIO,StringIO
from django.http import HttpResponse
from django.utils import timezone
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
import xlsxwriter

def download(content,filename,mime):
    r=HttpResponse(content,content_type=mime)
    r["Content-Disposition"]=f'attachment; filename="{filename}"'
    r["Cache-Control"]="private, no-store"
    return r

def date(x):
    return timezone.localtime(x).strftime("%d/%m/%Y")

def printable(title,rows,filename):
    data=BytesIO()
    c=Canvas(data,pagesize=(595,842))
    c.setTitle(title)
    def start():
        c.setFillColor("#223A89")
        c.rect(0,752,595,90,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1)
        c.setFont("Helvetica-Bold",13)
        c.drawString(40,802,"N E X U S    S T U D I O S")
        c.setFont("Helvetica",10)
        c.drawString(40,780,"Santa Rosa   /   El Oro, Ecuador")
        c.drawRightString(555,799,title)
        c.setFillColor("#223A89")
        c.drawString(40,33,"Documento comercial interno. Sin validez tributaria.")
        c.drawRightString(555,33,str(c.getPageNumber()))
        return 716
    y=start()
    for label,value in rows:
        for paragraph in str(value).splitlines() or [""]:
            for line in simpleSplit(" ".join(word[i:i+47] for word in paragraph.split() for i in range(0,len(word),47)),"Helvetica",11,348) or [""]:
                if y<70:
                    c.showPage()
                    y=start()
                c.setFillColor("#223A89")
                c.setFont("Helvetica-Bold",10)
                c.drawString(40,y,label)
                label=""
                c.setFillColor("#101B35")
                c.setFont("Helvetica",11)
                c.drawString(200,y,line)
                y-=16
        y-=10
    c.save()
    return download(data.getvalue(),filename+".pdf","application/pdf")

def document(q):
    rows=[("Proforma",q.code+"   /   "+date(q.created)),("Estado actual",q.status),
          ("Válida hasta",q.valid.strftime("%d/%m/%Y")),("Cliente",q.name),
          (q.get_identity_display(),q.number or "—"),("Servicio",q.service),("Alcance",q.details),
          ("Precio",q.price),("Descuento",q.discount),("Base",q.base),(f"Impuesto {q.rate} %",q.tax),("Total USD",q.total)]
    if q.state=="sale":
        rows.extend([("Venta interna",date(q.decided)),("Pagos",q.paid),("Créditos internos",q.credit),("Saldo USD",q.balance)])
        rows.extend((m.get_kind_display(),f"{date(m.created)}   /   USD {m.amount}   /   {m.note}") for m in q.entries.all())
    return printable("PROFORMA Y ESTADO DE CUENTA",rows,q.code)

def report(docs,entries,t,fmt):
    rows=[["Fecha","Tipo","Proforma","Concepto","Importe USD","Saldo USD","Registrado por"]]
    for d in docs:
        rows.append([date(d.created),d.status,d.code,d.name+" · "+d.service,d.total,d.balance,d.actor.username])
    for m in entries:
        rows.append([date(m.created),m.get_kind_display(),m.quote.code if m.quote else "",m.note,m.amount,"",m.actor.username])
    summary=[("Ingresos",t["income"]),("Gastos",t["expenses"]),("Flujo neto",t["net"]),("Por cobrar",t["due"])]
    if fmt=="pdf":
        return printable("Resumen acumulado en USD",summary+[(r[0]+"  "+r[2]," / ".join(str(v) for v in [r[1],r[3],r[4],("Saldo "+str(r[5])) if r[5]!="" else "",r[6]] if v!="")) for r in rows[1:]],"finanzas")
    rows.extend([["","Resumen","",label,val,"",""] for label,val in summary])
    if fmt=="csv":
        out=StringIO()
        writer=csv.writer(out,delimiter=";",quoting=csv.QUOTE_ALL)
        for row in rows:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])
        return download(out.getvalue().encode("utf-8-sig"),"finanzas.csv","text/csv; charset=utf-8")
    out=BytesIO()
    with xlsxwriter.Workbook(out,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as book:
        sheet=book.add_worksheet("Finanzas")
        header=book.add_format({"bold":True,"bg_color":"#223A89","font_color":"white"})
        usd=book.add_format({"num_format":"0.00"})
        sheet.freeze_panes(1,0)
        sheet.set_column(0,6,22)
        sheet.set_column(3,3,54)
        sheet.set_column(4,5,18,usd)
        for i,row in enumerate(rows):
            sheet.write_row(i,0,row,header if not i else None)
    return download(out.getvalue(),"finanzas.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
