"""Portable video session embedded in a normal editor project."""
import json, zipfile, uuid, os, tempfile
from pathlib import Path

def _write_session(document,path,settings,state,edit_history=None,excluded=()):
    document.save(path,settings)
    with zipfile.ZipFile(path,'a',zipfile.ZIP_DEFLATED) as z:
        if state is not None:
            state=dict(state);info=dict(state['info']);folder=Path(info['folder']);files=[]
            for source in list(folder.glob('frame_*.png'))+list(folder.glob('thumb_*.jpg'))+list((folder/'edits').glob('*.scontorno')):
                if source.resolve() in excluded: continue
                relative=source.relative_to(folder).as_posix();name='video/cache/'+relative
                z.write(source,name);files.append((name,relative))
            results={};state['result_modes']={str(i):'processed_'+Path(p).parent.name[-8:] for i,p in state['results'].items()}
            for index,source in state['results'].items():
                name=f'video/results/{int(index):08d}.png';z.write(source,name);results[str(index)]=name
            info.pop('folder',None);state.update(info=info,results=results,files=files)
            z.writestr('video/session.json',json.dumps(state,ensure_ascii=False))
        if edit_history:
            from history_archive import write_edit_history
            write_edit_history(z,document,edit_history)

def save_session(document,path,settings,state,edit_history=None):
    destination=Path(path).resolve()
    created=not destination.exists()
    descriptor,tempname=tempfile.mkstemp(prefix='.'+destination.stem+'_',suffix='.tmp',dir=destination.parent)
    os.close(descriptor);temporary=Path(tempname)
    try:
        _write_session(document,temporary,settings,state,edit_history,(destination,temporary.resolve()))
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None: raise ValueError('Archivio del progetto incompleto.')
            json.loads(archive.read('project.json'))
            if state is not None: json.loads(archive.read('video/session.json'))
        os.replace(temporary,destination)
    finally:
        if temporary.exists(): temporary.unlink()
    from windows_preview import notify_project_saved
    notify_project_saved(destination,created)

def load_session(path,cache):
    with zipfile.ZipFile(path) as z:
        if 'video/session.json' not in z.namelist(): return None
        state=json.loads(z.read('video/session.json'));folder=Path(cache)/uuid.uuid4().hex;folder.mkdir(parents=True)
        for name,relative in state.pop('files'):
            target=(folder/relative).resolve()
            if not target.is_relative_to(folder.resolve()): raise ValueError('Percorso video non valido.')
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(name))
        resultfolder=folder/'restored_results';resultfolder.mkdir();results={}
        for index,name in state['results'].items():
            target=resultfolder/f'frame_{int(index):08d}.png';target.write_bytes(z.read(name));results[int(index)]=str(target)
        # Preserve the saved processed edit mode after relocating result images.
        for index,oldmode in state.get('result_modes',{}).items():
            source=folder/'edits'/f'{oldmode}_{int(index):08d}.scontorno'
            if source.exists(): source.rename(source.with_name(f'processed_{resultfolder.name[-8:]}_{int(index):08d}.scontorno'))
        state['info']['folder']=str(folder);state['results']=results;return state
