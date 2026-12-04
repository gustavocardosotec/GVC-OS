#!/usr/bin/env python3
"""GVC App Store — catálogo GTK3 de pacotes APT e aplicativos Flatpak."""
import os, re, sys, json, shutil, signal, subprocess, threading, time, gzip, hashlib, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
gi.require_version('GdkPixbuf','2.0')
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gvc_version import get_version, user_agent
import updater

APP='gvc-app-store'; HOME=Path.home(); CACHE=HOME/'.cache/gvc-os/app-store'; CACHE.mkdir(parents=True,exist_ok=True)
THEME=HOME/'.config/gvc-os/theme'
CATEGORIES=['Todos','Internet','Escritório','Multimídia','Gráficos','Desenvolvimento','Sistema','Jogos','Utilitários']

def human_size(value, factor=1):
    try: size=float(value)*factor
    except (TypeError,ValueError): return ''
    for unit in ('B','KB','MB','GB','TB'):
        if size<1024 or unit=='TB': return f'{size:.1f} {unit}'
        size/=1024

def run(cmd, timeout=20):
    try: return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,check=False)
    except Exception as exc: return subprocess.CompletedProcess(cmd,1,'',str(exc))

def notify(title,msg):
    if shutil.which('gvc-notify'): subprocess.Popen(['gvc-notify','send',title,msg],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    elif shutil.which('notify-send'): subprocess.Popen(['notify-send',title,msg],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def category_for(name,desc):
    x=(name+' '+desc).lower()
    rules=[('Internet',('browser','firefox','chromium','mail','email','telegram','discord','chat','network','ssh','thunderbird')),
           ('Escritório',('office','writer','spreadsheet','libreoffice','pdf','document','calendar')),
           ('Multimídia',('audio','video','music','media','vlc','mpv','obs','audacity','kdenlive')),
           ('Gráficos',('image','photo','paint','gimp','inkscape','krita','graphics','drawing')),
           ('Desenvolvimento',('developer','programming','code','git','python','compiler','ide','editor')),
           ('Jogos',('game','steam','gaming')),
           ('Sistema',('system','disk','partition','firewall','backup','monitor','hardware','utility'))]
    for cat,words in rules:
        if any(w in x for w in words): return cat
    return 'Utilitários'

def installed_apt():
    out=run(['dpkg-query','-W','-f=${binary:Package}\t${Version}\n'],30).stdout
    return {line.split('\t',1)[0].split(':')[0]:line.split('\t',1)[1] for line in out.splitlines() if '\t' in line}

def installed_flatpak():
    out=run(['flatpak','list','--app','--columns=application,name,version'],30).stdout
    result={}
    for line in out.splitlines():
        parts=line.split('\t')
        if parts: result[parts[0]]={'name':parts[1] if len(parts)>1 else parts[0],'version':parts[2] if len(parts)>2 else ''}
    return result

def apt_catalog():
    installed=installed_apt(); result=[]
    names=set(run(['bash','-lc','apt-cache pkgnames'],30).stdout.splitlines())
    dump=run(['apt-cache','dumpavail'],60).stdout
    for block in dump.split('\n\n'):
        fields={}
        for line in block.splitlines():
            if line and not line[0].isspace() and ':' in line:
                k,v=line.split(':',1); fields[k]=v.strip()
        name=fields.get('Package','')
        if name not in names or not re.fullmatch(r'[a-z0-9][a-z0-9+.-]+',name): continue
        desc=fields.get('Description','')
        if not desc or desc.startswith('transitional package'): continue
        version=fields.get('Version','')
        cat=category_for(name,desc)
        result.append({'id':name,'name':name,'description':desc,'category':cat,'source':'apt','installed':name in installed,'version':installed.get(name,version),'download_size':fields.get('Size',''),'installed_size':fields.get('Installed-Size',''),'icon':'application-x-executable'})
    return result

def flatpak_catalog():
    if not shutil.which('flatpak'): return []
    installed=installed_flatpak()
    out=run(['flatpak','remote-ls','flathub','--app','--columns=application,name,description'],60).stdout
    result=[]
    for line in out.splitlines():
        parts=line.split('\t')
        if not parts or '.' not in parts[0]: continue
        appid=parts[0]; name=parts[1] if len(parts)>1 and parts[1] else appid.rsplit('.',1)[-1]
        desc=parts[2] if len(parts)>2 else 'Aplicativo Flatpak do Flathub'
        result.append({'id':appid,'name':name,'description':desc,'category':category_for(name,desc),'source':'flatpak','installed':appid in installed,'version':installed.get(appid,{}).get('version',''),'download_size':'','installed_size':'','icon':'application-x-executable'})
    return result

def appstream_metadata():
    """Lê metadados AppStream já baixados pelo APT/Flatpak; não inventa notas nem avaliações."""
    files=[]
    for base in ['/usr/share/swcatalog/xml','/var/lib/flatpak/appstream','/var/lib/flatpak/appstream/flathub/x86_64/active',
                 str(HOME/'.local/share/flatpak/appstream')]:
        path=Path(base)
        if path.is_file() and path.suffix=='.gz': files.append(path)
        elif path.is_dir(): files.extend(path.rglob('*.xml.gz'))
    result={}
    icon_indexes={}
    def cached_icon(root, name):
        root=Path(root)
        if root not in icon_indexes:
            index={}
            try:
                for candidate in root.rglob('*'):
                    if candidate.is_file(): index.setdefault(candidate.name,str(candidate))
            except OSError: pass
            icon_indexes[root]=index
        return icon_indexes[root].get(name,'')
    for file in files:
        try:
            with gzip.open(file,'rb') as fh: root=ET.fromstring(fh.read())
        except Exception: continue
        base=file.parent
        for comp in root.findall('.//component'):
            appid=(comp.findtext('id') or '').strip()
            if not appid: continue
            def plain(node):
                if node is None:return ''
                return ' '.join(t.strip() for t in node.itertext() if t.strip())
            info={'name':plain(comp.find('name')),'summary':plain(comp.find('summary')),
                  'description':plain(comp.find('description')),'developer':plain(comp.find('developer_name')),
                  'license':comp.findtext('project_license') or '', 'screenshots':[], 'icon_path':'', 'rating':None}
            for icon in comp.findall('icon'):
                if icon.get('type')=='cached':
                    candidate=base/'icons'/icon.text if icon.text else None
                    if candidate and candidate.is_file(): info['icon_path']=str(candidate); break
                    if icon.text:
                        icon_name=Path(icon.text).name
                        for icon_root in (base/'icons', Path('/usr/share/swcatalog/icons')):
                            info['icon_path']=cached_icon(icon_root,icon_name)
                            if info['icon_path']: break
                        if info['icon_path']: break
            for image in comp.findall('.//screenshots/screenshot/image'):
                url=(image.text or '').strip()
                if url.startswith('https://'): info['screenshots'].append(url)
            rating=comp.findtext('rating')
            try:
                value=float(rating) if rating else None
                if value is not None and 0 <= value <= 5: info['rating']=value
            except ValueError: pass
            result[appid]=info
            for package in comp.findall('pkgname'):
                if package.text: result[package.text.strip()]=info
    return result

def catalog():
    cache=CACHE/'catalog.json'
    if cache.exists() and time.time()-cache.stat().st_mtime<1800:
        try: return json.loads(cache.read_text())
        except Exception: pass
    apps=apt_catalog()+flatpak_catalog()
    metadata=appstream_metadata()
    for app in apps:
        info=metadata.get(app['id']) or metadata.get(app['id']+'.desktop')
        if info:
            app['name']=info['name'] or app['name']
            app['description']=info['summary'] or app['description']
            app['long_description']=info['description'] or app['description']
            app['developer']=info['developer']
            app['license']=info['license']
            app['screenshots']=info['screenshots']
            app['icon_path']=info['icon_path']
            app['rating']=info['rating']
    # Deduplicação estável e cache para não repetir chamadas apt-cache a cada abertura.
    seen=set(); unique=[]
    for a in apps:
        key=(a['source'],a['id'])
        if key not in seen: seen.add(key); unique.append(a)
    cache.write_text(json.dumps(unique,ensure_ascii=False))
    return unique

class Store:
    def __init__(self):
        self.apps=[]; self.current_process=None; self.cancelled=False; self.active_app=None; self.job_running=False; self.job_queue=[]
        self.window=Gtk.Window(title='GVC App Store'); self.window.set_default_size(1120,760); self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.connect('destroy',Gtk.main_quit)
        self.apply_theme()
        root=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12); root.set_border_width(18); self.window.add(root)
        top=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=12)
        title=Gtk.Label(label='GVC App Store',xalign=0); title.get_style_context().add_class('title'); top.pack_start(title,True,True,0)
        self.search=Gtk.SearchEntry(); self.search.set_placeholder_text('Buscar aplicativos…'); self.search.set_size_request(300,-1); self.search.connect('search-changed',lambda *_:self.refresh_view()); top.pack_end(self.search,False,False,0)
        self.category=Gtk.ComboBoxText();
        for c in CATEGORIES:self.category.append_text(c)
        self.category.set_active(0); self.category.connect('changed',lambda *_:self.refresh_view()); top.pack_end(self.category,False,False,0)
        refresh=Gtk.Button(label='Atualizar catálogo'); refresh.connect('clicked',lambda *_:self.refresh_catalog()); top.pack_end(refresh,False,False,0)
        root.pack_start(top,False,False,0)
        self.notebook=Gtk.Notebook(); root.pack_start(self.notebook,True,True,0)
        self.pages={}
        for name in ('Explorar','Instalados','Atualizações','Downloads'):
            page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); scroll=Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); scroll.add(page)
            self.notebook.append_page(scroll,Gtk.Label(label=name)); self.pages[name]=page
        self.status=Gtk.Label(label='Carregando catálogo…',xalign=0); root.pack_start(self.status,False,False,0)
        self.download_status=Gtk.Label(label='Nenhuma operação em andamento.',xalign=0); self.pages['Downloads'].pack_start(self.download_status,False,False,8)
        self.download_queue_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6); self.pages['Downloads'].pack_start(self.download_queue_box,False,False,8)
        progressrow=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8)
        self.progress=Gtk.ProgressBar(); self.progress.set_show_text(True); progressrow.pack_start(self.progress,True,True,0)
        self.cancel_btn=Gtk.Button(label='Cancelar'); self.cancel_btn.set_sensitive(False); self.cancel_btn.connect('clicked',self.cancel_install); progressrow.pack_end(self.cancel_btn,False,False,0)
        root.pack_start(progressrow,False,False,0)
        self.window.show_all()
        self.set_loading(True)
        threading.Thread(target=self.load_catalog,daemon=True).start()

    def apply_theme(self):
        dark=THEME.read_text().strip()!='light' if THEME.exists() else True
        css=Gtk.CssProvider(); css.load_from_data((b'''window { background:#171b25;color:#f4f6fb; } .title {font-size:24px;font-weight:700;} .app-card {background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.12);border-radius:15px;padding:12px;} .muted {color:#9ba7bc;} button {border-radius:9px;padding:7px 12px;}''') if dark else b'''window { background:#f3f5f9;color:#18202b; } .title {font-size:24px;font-weight:700;} .app-card {background:#fff;border:1px solid #dce2ec;border-radius:15px;padding:12px;} .muted {color:#657287;} button {border-radius:9px;padding:7px 12px;}''',-1)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def set_loading(self,on): self.progress.set_pulse_step(.08); self.progress.set_text('Preparando catálogo…' if on else 'Pronto');
    def load_catalog(self):
        apps=catalog(); GLib.idle_add(self.catalog_loaded,apps)
    def catalog_loaded(self,apps):
        self.apps=apps; self.refresh_view(); self.status.set_text(f'{len(apps)} aplicativos disponíveis · APT e Flathub'); self.set_loading(False); return False

    def clear(self,box):
        for child in box.get_children():box.remove(child)
    def refresh_view(self):
        if not hasattr(self,'pages') or not self.apps:return
        q=self.search.get_text().casefold(); cat=self.category.get_active_text() or 'Todos'
        filtered=[a for a in self.apps if (cat=='Todos' or a['category']==cat) and (not q or q in (a['name']+' '+a['description']+' '+a['id']).casefold())]
        self.fill_explore(filtered)
        installed=[a for a in self.apps if a['installed']]
        self.fill_grid(self.pages['Instalados'],installed)
        GLib.idle_add(self.refresh_updates)

    def fill_explore(self,apps):
        box=self.pages['Explorar']; self.clear(box)
        if not apps:
            box.pack_start(Gtk.Label(label='Nenhum aplicativo encontrado.',xalign=0),False,False,10); box.show_all(); return
        featured=sorted(apps,key=lambda a:(a.get('rating') is None, -(a.get('rating') or 0), not a['installed'], a['name'].casefold()))[:8]
        heading=Gtk.Label(label='Destaques',xalign=0); heading.get_style_context().add_class('title'); box.pack_start(heading,False,False,4)
        flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(4); flow.set_min_children_per_line(1); flow.set_row_spacing(10); flow.set_column_spacing(10); flow.set_homogeneous(True)
        for app in featured: flow.add(self.card(app))
        box.pack_start(flow,False,False,0)
        sep=Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL); box.pack_start(sep,False,False,10)
        title=Gtk.Label(label='Catálogo completo',xalign=0); title.get_style_context().add_class('title'); box.pack_start(title,False,False,4)
        rest=[a for a in apps if a not in featured]
        rest_flow=Gtk.FlowBox(); rest_flow.set_selection_mode(Gtk.SelectionMode.NONE); rest_flow.set_max_children_per_line(4); rest_flow.set_min_children_per_line(1); rest_flow.set_row_spacing(10); rest_flow.set_column_spacing(10); rest_flow.set_homogeneous(True)
        for app in rest[:300]: rest_flow.add(self.card(app))
        box.pack_start(rest_flow,True,True,0)
        box.show_all()

    def fill_grid(self,box,apps):
        self.clear(box)
        flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(4); flow.set_min_children_per_line(1); flow.set_row_spacing(10); flow.set_column_spacing(10); flow.set_homogeneous(True)
        box.pack_start(flow,True,True,4)
        for app in apps[:300]:flow.add(self.card(app))
        if not apps:box.pack_start(Gtk.Label(label='Nenhum aplicativo encontrado.',xalign=0),False,False,10)
        box.show_all()

    def icon(self,app,size=48):
        icon_path=app.get('icon_path')
        if icon_path and Path(icon_path).is_file():
            try:
                pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_path,size,size,True)
                return Gtk.Image.new_from_pixbuf(pix)
            except Exception:pass
        theme=Gtk.IconTheme.get_default(); info=theme.lookup_icon(app.get('icon','application-x-executable'),size,0)
        if info:
            try:return Gtk.Image.new_from_pixbuf(info.load_icon())
            except Exception:pass
        img=Gtk.Image.new_from_icon_name('application-x-executable',Gtk.IconSize.DIALOG); img.set_pixel_size(size); return img

    def card(self,app):
        card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7); card.set_size_request(205,175); card.get_style_context().add_class('app-card')
        head=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=10); head.pack_start(self.icon(app),False,False,0)
        labels=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2); name=Gtk.Label(label=app['name'],xalign=0); name.set_line_wrap(True); name.get_style_context().add_class('settings-row-title'); labels.pack_start(name,False,False,0)
        source=Gtk.Label(label=('Flatpak' if app['source']=='flatpak' else 'Pacote Linux')+' · '+app['category'],xalign=0); source.get_style_context().add_class('muted'); labels.pack_start(source,False,False,0); head.pack_start(labels,True,True,0); card.pack_start(head,False,False,0)
        desc=Gtk.Label(label=app['description'][:105],xalign=0); desc.set_line_wrap(True); desc.set_lines(3); desc.get_style_context().add_class('muted'); card.pack_start(desc,True,True,0)
        actions=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=6)
        open_btn=Gtk.Button(label='Abrir'); open_btn.set_sensitive(app['installed']); open_btn.connect('clicked',lambda *_:self.open_app(app)); actions.pack_start(open_btn,False,False,0)
        btn=Gtk.Button(label='Remover' if app['installed'] else 'Instalar'); btn.connect('clicked',lambda *_:self.remove_app(app) if app['installed'] else self.install_app(app)); actions.pack_end(btn,False,False,0)
        if app['installed']:
            upd=Gtk.Button(label='Atualizar'); upd.connect('clicked',lambda *_:self.update_app(app)); actions.pack_end(upd,False,False,0)
        details=Gtk.Button(label='Detalhes'); details.connect('clicked',lambda *_:self.show_details(app)); actions.pack_end(details,False,False,0)
        card.pack_start(actions,False,False,0); return card

    def show_details(self,app):
        dialog=Gtk.Dialog(title=app['name'],transient_for=self.window,modal=True); dialog.set_default_size(620,520); dialog.add_button('Fechar',Gtk.ResponseType.CLOSE)
        box=dialog.get_content_area(); box.set_border_width(20); box.set_spacing(12)
        header=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=16); header.pack_start(self.icon(app,88),False,False,0)
        title=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5); title.pack_start(Gtk.Label(label=app['name'],xalign=0),False,False,0); title.pack_start(Gtk.Label(label=app['source'].upper()+' · '+app['category'],xalign=0),False,False,0); title.pack_start(Gtk.Label(label=(f"{app['rating']:.1f}/5 · AppStream" if app.get('rating') is not None else 'Sem avaliações'),xalign=0),False,False,0); header.pack_start(title,True,True,0); box.pack_start(header,False,False,0)
        for label,value in [('Descrição',app.get('long_description') or app['description']),('Desenvolvedor',app.get('developer') or 'Não informado'),('Identificador',app['id']),('Origem','Flatpak / Flathub' if app['source']=='flatpak' else 'Repositório Debian'),('Versão',app.get('version') or 'Disponível no repositório'),('Download',human_size(app.get('download_size')) or 'Tamanho informado pelo repositório indisponível'),('Instalado',human_size(app.get('installed_size'),1024) or 'Tamanho instalado indisponível'),('Licença',app.get('license') or 'Não informada'),('Avaliações',(f"{app['rating']:.1f}/5 · AppStream" if app.get('rating') is not None else 'Sem avaliações'))]:
            row=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3); row.pack_start(Gtk.Label(label=label,xalign=0),False,False,0); lab=Gtk.Label(label=value,xalign=0); lab.set_line_wrap(True); row.pack_start(lab,False,False,0); box.pack_start(row,False,False,4)
        screenshots=app.get('screenshots') or []
        if screenshots:
            box.pack_start(Gtk.Label(label='Capturas de tela',xalign=0),False,False,0)
            gallery=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8); box.pack_start(gallery,False,False,0)
            for url in screenshots[:4]:
                image=Gtk.Image.new_from_icon_name('image-x-generic',Gtk.IconSize.DIALOG); image.set_size_request(180,105); gallery.pack_start(image,False,False,0)
                threading.Thread(target=self.load_screenshot,args=(url,image),daemon=True).start()
        actions=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8)
        if app['installed']:
            actions.pack_start(Gtk.Button(label='Atualizar'),False,False,0)
            actions.get_children()[0].connect('clicked',lambda *_: (dialog.destroy(),self.update_app(app)))
            remove=Gtk.Button(label='Remover'); remove.connect('clicked',lambda *_: (dialog.destroy(),self.remove_app(app))); actions.pack_start(remove,False,False,0)
        else:
            install=Gtk.Button(label='Instalar'); install.connect('clicked',lambda *_: (dialog.destroy(),self.install_app(app))); actions.pack_start(install,False,False,0)
        box.pack_start(actions,False,False,8)
        dialog.show_all(); dialog.run(); dialog.destroy()

    def load_screenshot(self,url,image):
        try:
            key=hashlib.sha256(url.encode()).hexdigest()+'.png'; target=CACHE/key
            if not target.exists():
                req=urllib.request.Request(url,headers={'User-Agent':user_agent('GVC-App-Store')})
                with urllib.request.urlopen(req,timeout=12) as response:
                    if not response.geturl().startswith('https://'): return
                    data=response.read(3*1024*1024+1)
                if len(data)>3*1024*1024:return
                target.write_bytes(data)
            pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(target),180,105,True)
            def apply_image():
                if image.get_parent() is not None: image.set_from_pixbuf(pix)
                return False
            GLib.idle_add(apply_image)
        except Exception: pass

    def open_app(self,app):
        if app['source']=='flatpak':cmd=['flatpak','run',app['id']]
        else:
            # Use the installed desktop entry when available; fallback to common executable name.
            cmd=['gtk-launch',app['id']] if shutil.which('gtk-launch') else [app['id']]
        try:subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        except OSError as exc:self.message('Não foi possível abrir',str(exc),True)

    def run_job(self,app,remove=False,update=False):
        if self.job_running:
            self.job_queue.append((app,remove,update))
            self.refresh_queue()
            self.download_status.set_text(f"{app['name']} adicionado à fila")
            self.notebook.set_current_page(3)
            return
        self.start_job((app,remove,update))

    def start_job(self,job):
        app,remove,update=job
        self.job_running=True; self.cancelled=False; self.active_app=app
        self.cancel_btn.set_sensitive(True); self.progress.set_fraction(0); self.progress.set_text('Iniciando…')
        self.download_status.set_text(('Atualizando ' if update else 'Removendo ' if remove else 'Instalando ')+app['name'])
        self.notebook.set_current_page(3)
        threading.Thread(target=self.worker,args=(app,remove,update),daemon=True).start()

    def refresh_queue(self):
        self.clear(self.download_queue_box)
        for app,remove,update in self.job_queue:
            action='Atualizar' if update else 'Remover' if remove else 'Instalar'
            self.download_queue_box.pack_start(Gtk.Label(label=f"Na fila · {action}: {app['name']}",xalign=0),False,False,0)
        self.download_queue_box.show_all()

    def start_next_job(self):
        if self.job_running or not self.job_queue:return False
        job=self.job_queue.pop(0); self.refresh_queue(); self.start_job(job); return False

    def install_app(self,app):self.run_job(app,False)
    def remove_app(self,app):
        dialog=Gtk.MessageDialog(transient_for=self.window,modal=True,message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.CANCEL,text='Remover aplicativo?'); dialog.format_secondary_text(app['name']); ok=dialog.add_button('Remover',Gtk.ResponseType.OK)
        response=dialog.run(); dialog.destroy()
        if response==Gtk.ResponseType.OK:self.run_job(app,True)

    def update_app(self,app):self.run_job(app,False,True)

    def worker(self,app,remove,update=False):
        if app['source']=='flatpak':
            cmd=(['pkexec','flatpak','uninstall','-y',app['id']] if remove else ['pkexec','flatpak','update','-y',app['id']] if update else ['pkexec','flatpak','install','-y','flathub',app['id']])
        else:cmd=['pkexec','apt-get','remove' if remove else 'install','-y']+(['--only-upgrade'] if update else [])+['-o','Dpkg::Progress-Fancy=0',app['id']]
        try:
            self.current_process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
            for line in self.current_process.stdout:
                m=re.search(r'(\d{1,3})%',line)
                if m:GLib.idle_add(self.update_progress,min(1,float(m.group(1))/100),line.strip()[:100])
                elif line.strip():GLib.idle_add(self.progress.set_text,line.strip()[:100])
                if self.cancelled:self.current_process.terminate(); break
            code=self.current_process.wait()
        except Exception as exc:code=1; line=str(exc)
        GLib.idle_add(self.job_done,app,remove,code,update)

    def update_progress(self,value,text):self.progress.set_fraction(value); self.progress.set_text(text or f'{value:.0%}')
    def cancel_install(self,*_):
        self.cancelled=True
        self.job_queue.clear(); self.refresh_queue()
        if self.current_process:
            try:self.current_process.terminate()
            except Exception:pass
        self.progress.set_text('Cancelando…')
    def job_done(self,app,remove,code,update=False):
        self.cancel_btn.set_sensitive(False); self.current_process=None; self.job_running=False
        if code==0:
            self.progress.set_fraction(1); self.progress.set_text('Concluído'); notify('GVC App Store',('Atualizado: ' if update else 'Removido: ' if remove else 'Instalado: ')+app['name'])
            app['installed']=not remove
            self.download_status.set_text(('Atualizado: ' if update else 'Removido: ' if remove else 'Instalado: ')+app['name'])
            threading.Thread(target=self.reload_catalog,daemon=True).start()
        else:self.progress.set_text('Cancelado ou ocorreu um erro'); self.download_status.set_text('Operação cancelada ou falhou: '+app['name']); self.message('Operação não concluída',f'{app["name"]}: código {code}',True)
        if self.job_queue: GLib.idle_add(self.start_next_job)
        else: self.refresh_queue()
        return False
    def refresh_catalog(self):
        self.status.set_text('Atualizando catálogo APT, AppStream e Flathub…')
        threading.Thread(target=self.reload_catalog,daemon=True).start()

    def reload_catalog(self):
        cache=CACHE/'catalog.json'
        try:cache.unlink()
        except OSError:pass
        apps=catalog(); GLib.idle_add(self.catalog_loaded,apps)
    def refresh_updates(self):
        box=self.pages['Atualizações']; self.clear(box)
        apt=run(['apt','list','--upgradable'],30).stdout.splitlines()[1:]
        fp=run(['flatpak','remote-ls','--updates','--columns=application,name'],60).stdout.splitlines() if shutil.which('flatpak') else []
        items=[('APT',x.split('/',1)[0]) for x in apt if x.strip()]+[('Flatpak',x.split('\t')[0]) for x in fp if x.strip()]
        system=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6); system.get_style_context().add_class('app-card'); system.pack_start(Gtk.Label(label='Atualizações do GVC OS',xalign=0),False,False,0); system.pack_start(Gtk.Label(label='Verificação separada por manifesto assinado.',xalign=0),False,False,0); check=Gtk.Button(label='Verificar GVC OS'); check.connect('clicked',lambda *_:self.check_system_update()); system.pack_start(check,False,False,0); box.pack_start(system,False,False,8)
        if not items:box.pack_start(Gtk.Label(label='Seus aplicativos estão atualizados.',xalign=0),False,False,10)
        else:
            for source,name in items:
                row=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8); row.pack_start(Gtk.Label(label=f'{name} · {source}',xalign=0),True,True,0)
                btn=Gtk.Button(label='Atualizar'); app=next((a for a in self.apps if a['id']==name),None); btn.connect('clicked',lambda *_ ,a=app:self.update_app(a) if a else self.update_all()); row.pack_end(btn,False,False,0); box.pack_start(row,False,False,4)
            all_btn=Gtk.Button(label='Atualizar tudo'); all_btn.connect('clicked',lambda *_:self.update_all()); box.pack_start(all_btn,False,False,8)
        box.show_all(); return False
    def check_system_update(self):
        cfg={}
        try:cfg=json.loads(updater.CONFIG_FILE.read_text())
        except Exception:pass
        url=cfg.get('update_url','')
        if not url:self.message('Atualização do GVC OS','Configure a URL HTTPS do manifesto nas preferências de atualização.',True); return
        def worker():
            try:
                manifest=updater.fetch_manifest(url); version=str(manifest['version'])
                current=updater.installed_version()
                msg=f'GVC OS {version} disponível (instalado: {current}).' if updater.version_key(version)>updater.version_key(current) else f'O GVC OS {current} já está atualizado.'
                GLib.idle_add(self.message,'Verificação concluída',msg)
            except Exception as exc:GLib.idle_add(self.message,'Não foi possível verificar a atualização',str(exc),True)
        threading.Thread(target=worker,daemon=True).start()

    def update_all(self):
        if self.job_running:return
        self.job_running=True; self.cancelled=False; self.cancel_btn.set_sensitive(True); self.progress.set_fraction(0); self.progress.set_text('Atualizando pacotes…')
        self.download_status.set_text('Atualizando todos os pacotes APT e Flatpak')
        self.notebook.set_current_page(3)
        def work():
            code=0
            commands=[['pkexec','apt-get','update'],['pkexec','apt-get','upgrade','-y']]
            if shutil.which('flatpak'): commands.append(['pkexec','flatpak','update','-y'])
            for cmd in commands:
                if self.cancelled: code=130; break
                try:
                    self.current_process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
                    for line in self.current_process.stdout:
                        m=re.search(r'(\d{1,3})%',line)
                        if m: GLib.idle_add(self.update_progress,min(1,float(m.group(1))/100),line.strip()[:100])
                        elif line.strip(): GLib.idle_add(self.progress.set_text,line.strip()[:100])
                        if self.cancelled:
                            self.current_process.terminate(); break
                    code=self.current_process.wait()
                except Exception: code=1
                if code!=0: break
            GLib.idle_add(self.job_done_update,code)
        threading.Thread(target=work,daemon=True).start()
    def job_done_update(self,code):
        self.job_running=False; self.current_process=None; self.cancel_btn.set_sensitive(False); self.progress.set_fraction(1 if code==0 else 0); self.progress.set_text('Atualizado' if code==0 else 'Falha ao atualizar')
        self.download_status.set_text('Atualizações concluídas.' if code==0 else 'Atualização cancelada ou falhou.'); notify('GVC App Store','Atualizações concluídas.' if code==0 else 'Não foi possível concluir as atualizações.'); self.refresh_updates(); return False
    def message(self,title,msg,error=False):
        d=Gtk.MessageDialog(transient_for=self.window,modal=True,message_type=Gtk.MessageType.ERROR if error else Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.CLOSE,text=title); d.format_secondary_text(msg); d.run(); d.destroy()

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--updates-only': updater.update_monitor()
    else: Store(); Gtk.main()
