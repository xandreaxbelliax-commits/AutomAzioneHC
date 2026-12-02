using System;
using System.IO;
using System.IO.Compression;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Collections.Generic;
using System.Text.RegularExpressions;

[ComImport,Guid("b824b49d-22ac-4161-ac8a-9916e8fa3f7f"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IInitializeWithStream { void Initialize(IStream stream,uint mode); }
[ComImport,Guid("e357fccd-a995-4576-b01f-234630154e96"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IThumbnailProvider { void GetThumbnail(uint size,out IntPtr bitmap,out uint alpha); }

public sealed class ShellStream:Stream {
    IStream stream;
    public ShellStream(IStream value){stream=value;}
    public override bool CanRead{get{return true;}} public override bool CanSeek{get{return true;}} public override bool CanWrite{get{return false;}}
    public override long Length{get{System.Runtime.InteropServices.ComTypes.STATSTG stat;stream.Stat(out stat,1);return stat.cbSize;}}
    public override long Position{get{return Seek(0,SeekOrigin.Current);}set{Seek(value,SeekOrigin.Begin);}}
    public override int Read(byte[] buffer,int offset,int count){byte[] temp=offset==0?buffer:new byte[count];IntPtr p=Marshal.AllocHGlobal(4);try{stream.Read(temp,count,p);int n=Marshal.ReadInt32(p);if(offset!=0)Array.Copy(temp,0,buffer,offset,n);return n;}finally{Marshal.FreeHGlobal(p);}}
    public override long Seek(long offset,SeekOrigin origin){IntPtr p=Marshal.AllocHGlobal(8);try{stream.Seek(offset,(int)origin,p);return Marshal.ReadInt64(p);}finally{Marshal.FreeHGlobal(p);}}
    public override void Flush(){} public override void SetLength(long value){throw new NotSupportedException();} public override void Write(byte[] buffer,int offset,int count){throw new NotSupportedException();}
}

[ComVisible(true),Guid("54F2A642-97A4-4A74-A57F-625C900B6F35"),ClassInterface(ClassInterfaceType.None)]
public class ThumbnailProvider:IInitializeWithStream,IThumbnailProvider {
    IStream source;
    public void Initialize(IStream stream,uint mode){source=stream;}
    public void GetThumbnail(uint size,out IntPtr bitmap,out uint alpha){bitmap=IntPtr.Zero;alpha=2;using(var stream=new ShellStream(source))using(var result=Render(stream,(int)Math.Min(1024,Math.Max(32,size)))){bitmap=result.GetHbitmap(Color.FromArgb(0));}}
    public static Bitmap Render(Stream stream,int size){
        using(var zip=new ZipArchive(stream,ZipArchiveMode.Read,true)){
            var entry=zip.GetEntry("thumbnail.png");bool badge=entry!=null;
            if(entry==null){
                var metaEntry=zip.GetEntry("project.json");if(metaEntry==null||metaEntry.Length>4194304)throw new InvalidDataException();
                string text;using(var reader=new StreamReader(metaEntry.Open()))text=reader.ReadToEnd();
                var files=Regex.Matches(text,"\"file\"\\s*:\\s*\"(layers/[^\"]+)\"");int active=0;
                var match=Regex.Match(text,"\"active\"\\s*:\\s*(\\d+)");if(match.Success)int.TryParse(match.Groups[1].Value,out active);
                if(files.Count==0)throw new InvalidDataException();entry=zip.GetEntry(files[Math.Max(0,Math.Min(active,files.Count-1))].Groups[1].Value);
            }
            if(entry==null||entry.Length>268435456)throw new InvalidDataException();
            using(var input=entry.Open())using(var memory=new MemoryStream()){
                input.CopyTo(memory);memory.Position=0;
                using(var image=Image.FromStream(memory)){
                    double scale=Math.Min((double)size/image.Width,(double)size/image.Height);int w=Math.Max(1,(int)(image.Width*scale)),h=Math.Max(1,(int)(image.Height*scale));
                    var result=new Bitmap(w,h,System.Drawing.Imaging.PixelFormat.Format32bppArgb);
                    using(var graphics=Graphics.FromImage(result)){
                        graphics.InterpolationMode=InterpolationMode.HighQualityBicubic;graphics.DrawImage(image,0,0,w,h);
                        if(!badge){int s=Math.Max(16,Math.Min(w,h)/5),x=w-s-2,y=2;graphics.SmoothingMode=SmoothingMode.AntiAlias;graphics.FillEllipse(Brushes.MidnightBlue,x,y,s,s);graphics.FillPolygon(Brushes.LightCyan,new PointF[]{new PointF(x+s*.24f,y+s*.76f),new PointF(x+s*.3f,y+s*.3f),new PointF(x+s*.68f,y+s*.14f),new PointF(x+s*.83f,y+s*.3f),new PointF(x+s*.63f,y+s*.65f)});using(var pen=new Pen(Color.DeepSkyBlue,Math.Max(1,s/14)))graphics.DrawLine(pen,x+s*.17f,y+s*.86f,x+s*.7f,y+s*.27f);}
                    }return result;
                }
            }
        }
    }
}
