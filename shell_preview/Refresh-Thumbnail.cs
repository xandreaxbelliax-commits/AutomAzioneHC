using System;
using System.IO;
using System.Threading;
using System.Runtime.InteropServices;

[ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IThumbnailShellItem { }
[ComImport, Guid("f676c15d-596a-4ce2-8234-33996f445db1"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IThumbnailCacheRefresh {
    void GetThumbnail(IThumbnailShellItem item, uint size, uint flags,
        [MarshalAs(UnmanagedType.Interface)] out object bitmap, out uint cacheFlags, out Guid id);
}
class RefreshThumbnail {
    [DllImport("shell32.dll", CharSet=CharSet.Unicode, PreserveSig=false)]
    static extern void SHCreateItemFromParsingName(string path, IntPtr bind, ref Guid iid, out IThumbnailShellItem item);
    [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
    static extern void SHChangeNotify(uint change, uint flags, string path, IntPtr other);

    [STAThread] static int Main(string[] args) {
        if(args.Length!=1 || !File.Exists(args[0])) return 2;
        string path=Path.GetFullPath(args[0]);
        string extension=Path.GetExtension(path);
        if(!String.Equals(extension,".scontorno",StringComparison.OrdinalIgnoreCase) &&
           !String.Equals(extension,".aahc",StringComparison.OrdinalIgnoreCase)) return 2;
        bool success=false;string lastError="";
        // Explorer's rename/change notifications may arrive after the save has
        // returned. Rebuild again after they settle; do not invalidate the item
        // immediately after populating its cache.
        foreach(int delay in new int[]{300,900,1800}) {
        Thread.Sleep(delay);
        object cacheObject=null;IThumbnailShellItem item=null;
        try {
            Guid iid=typeof(IThumbnailShellItem).GUID;
            SHCreateItemFromParsingName(path,IntPtr.Zero,ref iid,out item);
            cacheObject=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("50ef4544-ac9f-4a8e-b21b-8a26180db13f")));
            var cache=(IThumbnailCacheRefresh)cacheObject;
            foreach(uint size in new uint[]{96,256,1024}) {
                object bitmap;uint flags;Guid id;
                cache.GetThumbnail(item,size,4,out bitmap,out flags,out id);
                if(bitmap!=null) Marshal.ReleaseComObject(bitmap);
            }
            success=true;lastError="";
        } catch(Exception error) {
            success=false;lastError=error.Message;
        } finally {
            if(item!=null) Marshal.ReleaseComObject(item);
            if(cacheObject!=null) Marshal.ReleaseComObject(cacheObject);
            SHChangeNotify(0x1000,0x2005,Path.GetDirectoryName(path),IntPtr.Zero);
        }
        }
        try {
            string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string folder=Path.Combine(local,"AutomAzioneHC","cache");
            Directory.CreateDirectory(folder);string log=Path.Combine(folder,"thumbnail-refresh.log");
            if(File.Exists(log) && new FileInfo(log).Length>131072)File.WriteAllText(log,"");
            File.AppendAllText(log,DateTime.Now.ToString("s")+" "+(success?"OK ":"ERRORE ")+path+" "+lastError+Environment.NewLine);
        } catch { }
        return success?0:1;
    }
}
