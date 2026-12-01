#!/usr/bin/env python3
"""GVC WORK - leitor/gravador mínimo de .docx e gravador de .pptx, só com a biblioteca padrão
(sem python-docx/python-pptx, para não inflar a ISO).
Autor: Gustavo Vicente Cardoso (GVC Dev)

Modelo de documento (GVC DOCS): lista de parágrafos
  {"align": "left|center|right|fill", "runs": [("t", texto, fmt) | ("i", png_bytes)]}
  fmt = {"b","i","u": bool, "fam": str|None, "size": float|None, "fg": "#RRGGBB"|None}
"""
import base64
import posixpath
import struct
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_JC = {"left": "left", "center": "center", "right": "right", "fill": "both"}
_JC_REV = {"left": "left", "start": "left", "center": "center", "right": "right", "end": "right", "both": "fill",
           "distribute": "fill"}


def png_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    return 400, 300


def _q(tag):
    return "{%s}%s" % (W, tag)


# ------------------------------------------------------------------ DOCX
def write_docx(path, paragraphs, title="Documento"):
    media, rels, body = [], [], []
    for p in paragraphs:
        x = ['<w:p><w:pPr><w:jc w:val="%s"/></w:pPr>' % _JC.get(p.get("align", "left"), "left")]
        for run in p["runs"]:
            if run[0] == "i":
                n = len(media) + 1
                media.append(run[1])
                rid = "rId%d" % (n + 10)
                rels.append((rid, "media/image%d.png" % n))
                wpx, hpx = png_size(run[1])
                cx, cy = wpx * 9525, hpx * 9525
                if cx > 5486400:
                    cy, cx = int(cy * 5486400 / cx), 5486400
                x.append(
                    '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                    '<wp:extent cx="%d" cy="%d"/><wp:docPr id="%d" name="Imagem %d"/>'
                    '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                    '<pic:pic><pic:nvPicPr><pic:cNvPr id="%d" name="img%d.png"/><pic:cNvPicPr/></pic:nvPicPr>'
                    '<pic:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                    '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
                    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
                    '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>' % (cx, cy, n, n, n, n, rid, cx, cy))
                continue
            _, text, f = run
            rpr = ""
            if f.get("fam"):
                rpr += '<w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/>' % ((escape(f["fam"], {'"': "&quot;"}),) * 3)
            if f.get("b"):
                rpr += "<w:b/>"
            if f.get("i"):
                rpr += "<w:i/>"
            if f.get("u"):
                rpr += '<w:u w:val="single"/>'
            if f.get("fg"):
                rpr += '<w:color w:val="%s"/>' % f["fg"].lstrip("#").upper()
            if f.get("size"):
                rpr += '<w:sz w:val="%d"/>' % int(round(f["size"] * 2))
            parts = text.split("\t")
            inner = '<w:tab/>'.join('<w:t xml:space="preserve">%s</w:t>' % escape(s) for s in parts)
            x.append("<w:r>%s%s</w:r>" % ("<w:rPr>%s</w:rPr>" % rpr if rpr else "", inner))
        x.append("</w:p>")
        body.append("".join(x))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="%s" xmlns:r="%s" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
           'xmlns:a="%s" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>%s'
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
           'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>' % (W, R, A, "".join(body)))
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="%s/officeDocument" Target="word/document.xml"/></Relationships>' % R)
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join('<Relationship Id="%s" Type="%s/image" Target="%s"/>' % (i, R, t) for i, t in rels)
                + "</Relationships>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        for i, data in enumerate(media, 1):
            z.writestr("word/media/image%d.png" % i, data)


def read_docx(path):
    """Importa texto, negrito/itálico/sublinhado, cor, fonte, tamanho, alinhamento e imagens PNG/JPEG (via bytes)."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
        rels = {}
        try:
            for r in ET.fromstring(z.read("word/_rels/document.xml.rels")):
                rels[r.get("Id")] = r.get("Target")
        except KeyError:
            pass
        paragraphs = []
        for p in root.iter(_q("p")):
            jc = p.find("%s/%s" % (_q("pPr"), _q("jc")))
            align = _JC_REV.get(jc.get(_q("val")), "left") if jc is not None else "left"
            runs = []
            for r in p.iter(_q("r")):
                rpr = r.find(_q("rPr"))
                f = {"b": False, "i": False, "u": False, "fam": None, "size": None, "fg": None}
                if rpr is not None:
                    def on(tag):
                        e = rpr.find(_q(tag))
                        return e is not None and e.get(_q("val"), "true") not in ("0", "false", "none")
                    f["b"], f["i"], f["u"] = on("b"), on("i"), on("u")
                    rf = rpr.find(_q("rFonts"))
                    if rf is not None:
                        f["fam"] = rf.get(_q("ascii"))
                    c = rpr.find(_q("color"))
                    if c is not None and c.get(_q("val"), "auto") != "auto":
                        f["fg"] = "#" + c.get(_q("val"))
                    s = rpr.find(_q("sz"))
                    if s is not None:
                        f["size"] = int(s.get(_q("val"))) / 2
                buf = ""
                for e in r:
                    if e.tag == _q("t"):
                        buf += e.text or ""
                    elif e.tag == _q("tab"):
                        buf += "\t"
                if buf:
                    runs.append(("t", buf, f))
                for blip in r.iter("{%s}blip" % A):
                    t = rels.get(blip.get("{%s}embed" % R))
                    if t:
                        try:
                            runs.append(("i", z.read("word/" + t.lstrip("/").replace("word/", ""))))
                        except KeyError:
                            pass
            paragraphs.append({"align": align, "runs": runs})
    return paragraphs or [{"align": "left", "runs": []}]


# ------------------------------------------------------------------ PPTX
def write_pptx(path, slides):
    """slides: [{"bg": "dark"|"light", "items": [texto|imagem]}] em coordenadas 960x540 (px = pt)."""
    E = 12700
    ns = ('xmlns:a="%s" xmlns:r="%s" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"' % (A, R))
    hdr = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    rel_t = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    media = []
    slide_xml, slide_rels = [], []
    for s in slides:
        bgc = "0A0A0A" if s.get("bg", "dark") == "dark" else "FFFFFF"
        auto = "FFFFFF" if s.get("bg", "dark") == "dark" else "111111"
        shapes, rels = [], []
        sid = 2
        for it in s["items"]:
            x, y, w, h = [int(it[k] * E) for k in ("x", "y", "w", "h")]
            sid += 1
            if it["type"] == "img":
                media.append(it["png"])
                rid = "rId%d" % (len(rels) + 2)
                rels.append((rid, len(media)))
                shapes.append(
                    '<p:pic><p:nvPicPr><p:cNvPr id="%d" name="Imagem %d"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
                    '<p:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                    '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
                    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>' % (sid, sid, rid, x, y, w, h))
            else:
                al = {"left": "l", "center": "ctr", "right": "r"}.get(it.get("align", "left"), "l")
                col = (it.get("color") or "#" + auto).lstrip("#").upper()
                rpr = '<a:rPr lang="pt-BR" sz="%d" b="%d" i="%d"><a:solidFill><a:srgbClr val="%s"/></a:solidFill>' % (
                    int(it.get("size", 28) * 100), 1 if it.get("b") else 0, 1 if it.get("i") else 0, col)
                fam = escape(it.get("font") or "Liberation Sans", {'"': "&quot;"})
                rpr += '<a:latin typeface="%s"/></a:rPr>' % fam
                paras = "".join(
                    '<a:p><a:pPr algn="%s"/><a:r>%s<a:t>%s</a:t></a:r></a:p>' % (al, rpr, escape(line))
                    for line in (it.get("text", "").split("\n") or [""]))
                shapes.append(
                    '<p:sp><p:nvSpPr><p:cNvPr id="%d" name="Texto %d"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
                    '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
                    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                    '<p:txBody><a:bodyPr wrap="square" rtlCol="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>%s</p:txBody></p:sp>'
                    % (sid, sid, x, y, w, h, paras))
        slide_xml.append(
            hdr + '<p:sld %s><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="%s"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
                  '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                  '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
                  '%s</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>' % (ns, bgc, "".join(shapes)))
        slide_rels.append(
            hdr + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  '<Relationship Id="rId1" Type="%s/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>' % rel_t
            + "".join('<Relationship Id="%s" Type="%s/image" Target="../media/image%d.png"/>' % (i, rel_t, n) for i, n in rels)
            + "</Relationships>")
    n = len(slides)
    ct = (hdr + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
          '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
          '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
          '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
          + "".join('<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % i
                    for i in range(1, n + 1)) + "</Types>")
    rels_ns = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
    root_rels = hdr + '<Relationships %s><Relationship Id="rId1" Type="%s/officeDocument" Target="ppt/presentation.xml"/></Relationships>' % (rels_ns, rel_t)
    pres = (hdr + '<p:presentation %s><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:sldIdLst>%s</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
            % (ns, "".join('<p:sldId id="%d" r:id="rId%d"/>' % (255 + i, i + 1) for i in range(1, n + 1))))
    pres_rels = (hdr + '<Relationships %s><Relationship Id="rId1" Type="%s/slideMaster" Target="slideMasters/slideMaster1.xml"/>' % (rels_ns, rel_t)
                 + "".join('<Relationship Id="rId%d" Type="%s/slide" Target="slides/slide%d.xml"/>' % (i + 1, rel_t, i) for i in range(1, n + 1))
                 + '<Relationship Id="rId%d" Type="%s/theme" Target="theme/theme1.xml"/></Relationships>' % (n + 2, rel_t))
    grp = ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree>')
    master = (hdr + '<p:sldMaster %s><p:cSld>%s</p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
              'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
              '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>' % (ns, grp))
    master_rels = (hdr + '<Relationships %s><Relationship Id="rId1" Type="%s/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                   '<Relationship Id="rId2" Type="%s/theme" Target="../theme/theme1.xml"/></Relationships>' % (rels_ns, rel_t, rel_t))
    layout = (hdr + '<p:sldLayout %s type="blank"><p:cSld name="Em branco">%s</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>' % (ns, grp))
    layout_rels = (hdr + '<Relationships %s><Relationship Id="rId1" Type="%s/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>' % (rels_ns, rel_t))

    def fills(k):
        return "".join('<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' for _ in range(k))
    theme = (hdr + '<a:theme xmlns:a="%s" name="GVC"><a:themeElements><a:clrScheme name="GVC">'
             '<a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="0A0A0A"/></a:dk2>'
             '<a:lt2><a:srgbClr val="EEEEEE"/></a:lt2><a:accent1><a:srgbClr val="FCB825"/></a:accent1><a:accent2><a:srgbClr val="F4511E"/></a:accent2>'
             '<a:accent3><a:srgbClr val="1565C0"/></a:accent3><a:accent4><a:srgbClr val="2E7D32"/></a:accent4><a:accent5><a:srgbClr val="757575"/></a:accent5>'
             '<a:accent6><a:srgbClr val="D32F2F"/></a:accent6><a:hlink><a:srgbClr val="FCB825"/></a:hlink><a:folHlink><a:srgbClr val="757575"/></a:folHlink>'
             '</a:clrScheme><a:fontScheme name="GVC"><a:majorFont><a:latin typeface="Liberation Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
             '<a:minorFont><a:latin typeface="Liberation Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
             '<a:fmtScheme name="GVC"><a:fillStyleLst>%s</a:fillStyleLst><a:lnStyleLst>%s</a:lnStyleLst>'
             '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
             '<a:bgFillStyleLst>%s</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'
             % (A, fills(3), "".join('<a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' for _ in range(3)), fills(3)))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("ppt/presentation.xml", pres)
        z.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        z.writestr("ppt/slideMasters/slideMaster1.xml", master)
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        z.writestr("ppt/slideLayouts/slideLayout1.xml", layout)
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        z.writestr("ppt/theme/theme1.xml", theme)
        for i, (sx, sr) in enumerate(zip(slide_xml, slide_rels), 1):
            z.writestr("ppt/slides/slide%d.xml" % i, sx)
            z.writestr("ppt/slides/_rels/slide%d.xml.rels" % i, sr)
        for i, data in enumerate(media, 1):
            z.writestr("ppt/media/image%d.png" % i, data)


# ------------------------------------------------------------------ PPTX (leitura)
_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_PR = "http://schemas.openxmlformats.org/package/2006/relationships"


def _a(tag):
    return "{%s}%s" % (A, tag)


def _p(tag):
    return "{%s}%s" % (_P, tag)


def _rels(z, name):
    out = {}
    try:
        for r in ET.fromstring(z.read(name)):
            out[r.get("Id")] = r.get("Target")
    except KeyError:
        pass
    return out


def read_pptx(path):
    """Importa slides: caixas de texto (fonte, tamanho, N/I, cor, alinhamento) e imagens, em coordenadas 960x540.
    Retorna [{\"bg\": \"dark\"|\"light\", \"items\": [{type: text|img, x, y, w, h, ...}]}]. Imagens vêm como bytes originais."""
    out = []
    with zipfile.ZipFile(path) as z:
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        sz = pres.find(_p("sldSz"))
        cx = int(sz.get("cx")) if sz is not None else 12192000
        sc = 960.0 / (cx / 12700.0)
        rels = _rels(z, "ppt/_rels/presentation.xml.rels")
        ids = [e.get("{%s}id" % R) for e in pres.iter(_p("sldId"))]
        for rid in ids:
            target = rels.get(rid)
            if not target:
                continue
            spath = posixpath.normpath(posixpath.join("ppt", target))
            root = ET.fromstring(z.read(spath))
            srels = _rels(z, posixpath.join(posixpath.dirname(spath), "_rels", posixpath.basename(spath) + ".rels"))
            bg = "light"
            clr = root.find(".//%s//%s" % (_p("bg"), _a("srgbClr")))
            if clr is not None and len(clr.get("val", "")) == 6:
                v = clr.get("val")
                lum = (0.299 * int(v[0:2], 16) + 0.587 * int(v[2:4], 16) + 0.114 * int(v[4:6], 16)) / 255
                bg = "dark" if lum < 0.5 else "light"
            items = []
            for el in root.iter():
                if el.tag == _p("pic"):
                    blip = el.find(".//%s" % _a("blip"))
                    xf = el.find(".//%s" % _a("xfrm"))
                    if blip is None or xf is None:
                        continue
                    tgt = srels.get(blip.get("{%s}embed" % R))
                    if not tgt:
                        continue
                    try:
                        data = z.read(posixpath.normpath(posixpath.join(posixpath.dirname(spath), tgt)))
                    except KeyError:
                        continue
                    off, ext = xf.find(_a("off")), xf.find(_a("ext"))
                    items.append({"type": "img", "png": data, "x": int(off.get("x")) / 12700 * sc, "y": int(off.get("y")) / 12700 * sc,
                                  "w": int(ext.get("cx")) / 12700 * sc, "h": int(ext.get("cy")) / 12700 * sc})
                elif el.tag == _p("sp"):
                    tb = el.find(_p("txBody"))
                    if tb is None:
                        continue
                    paras = []
                    for para in tb.findall(_a("p")):
                        line = []
                        for node in para:
                            if node.tag == _a("r"):
                                t = node.find(_a("t"))
                                line.append(t.text or "" if t is not None else "")
                            elif node.tag == _a("br"):
                                line.append("\n")
                        paras.append("".join(line))
                    text = "\n".join(paras).strip("\n")
                    if not text.strip():
                        continue
                    ph = el.find(".//%s" % _p("ph"))
                    kind = ph.get("type", "body") if ph is not None else None
                    xf = el.find(".//%s/%s" % (_p("spPr"), _a("xfrm")))
                    big = kind in ("title", "ctrTitle")
                    if xf is not None and xf.find(_a("off")) is not None:
                        off, ext = xf.find(_a("off")), xf.find(_a("ext"))
                        x, y = int(off.get("x")) / 12700 * sc, int(off.get("y")) / 12700 * sc
                        w, h = int(ext.get("cx")) / 12700 * sc, int(ext.get("cy")) / 12700 * sc
                    elif big:
                        x, y, w, h = 60, 40, 840, 100
                    elif kind == "subTitle":
                        x, y, w, h = 60, 160, 840, 80
                    else:
                        x, y, w, h = 60, 150, 840, 330
                    rpr = el.find(".//%s" % _a("rPr"))
                    size, b, i, col, fam = (40 if big else 24), big, False, None, None
                    if rpr is not None:
                        if rpr.get("sz"):
                            size = int(rpr.get("sz")) / 100 * sc
                        b = rpr.get("b") == "1" or (big and rpr.get("b") != "0")
                        i = rpr.get("i") == "1"
                        c = rpr.find("%s/%s" % (_a("solidFill"), _a("srgbClr")))
                        col = "#" + c.get("val").upper() if c is not None else None
                        lat = rpr.find(_a("latin"))
                        fam = lat.get("typeface") if lat is not None else None
                    ppr = el.find(".//%s" % _a("pPr"))
                    al = {"ctr": "center", "r": "right"}.get(ppr.get("algn") if ppr is not None else None, "left")
                    if big and ppr is None:
                        al = "center" if kind == "ctrTitle" else "left"
                    items.append({"type": "text", "x": x, "y": y, "w": w, "h": h, "text": text, "font": fam or "Sans",
                                  "size": size, "b": bool(b), "i": i, "align": al, "color": col})
            out.append({"bg": bg, "items": items})
    return out


def b64(data):
    return base64.b64encode(data).decode()
