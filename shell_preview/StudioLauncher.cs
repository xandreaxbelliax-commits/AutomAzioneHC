using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;
[assembly:AssemblyTitle("Scontorno Studio")]
[assembly:AssemblyProduct("Scontorno Studio")]
public static class StudioLauncher {
    public static string Quote(string value) {
        var result=new StringBuilder("\"");int slashes=0;
        foreach(char c in value) {
            if(c=='\\'){slashes++;continue;}
            if(c=='\"'){result.Append('\\',slashes*2+1).Append(c);slashes=0;continue;}
            result.Append('\\',slashes).Append(c);slashes=0;
        }
        return result.Append('\\',slashes*2).Append('"').ToString();
    }
    public static ProcessStartInfo StartInfo(string root,string[] args) {
        string python=Path.Combine(root,".venv","Scripts","pythonw.exe");
        if(!File.Exists(python))python=Path.Combine(root,".venv","Scripts","python.exe");
        var arguments=new StringBuilder(Quote(Path.Combine(root,"app.py")));
        foreach(string arg in args)arguments.Append(' ').Append(Quote(arg));
        return new ProcessStartInfo(python,arguments.ToString()) {
            WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true
        };
    }
    [STAThread] public static int Main(string[] args) {
        try {
            string root=Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            Process.Start(StartInfo(root,args));return 0;
        } catch(Exception error) {
            MessageBox.Show("Impossibile avviare Scontorno Studio.\n"+error.Message,"Scontorno Studio",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;
        }
    }
}
