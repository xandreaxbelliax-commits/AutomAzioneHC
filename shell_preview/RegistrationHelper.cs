using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Security.Cryptography;
using Microsoft.Win32;

[DataContract]
sealed class RegistrationBackup
{
    [DataMember] public int SchemaVersion;
    [DataMember] public string InstallPath;
    [DataMember] public List<RegistryValueBackup> Values;
    [DataMember] public List<RegistryKeyBackup> Keys;
}

[DataContract]
sealed class RegistryValueBackup
{
    [DataMember] public string Path;
    [DataMember] public string Name;
    [DataMember] public string Expected;
    [DataMember] public bool Existed;
    [DataMember] public string PreviousValue;
}

[DataContract]
sealed class RegistryKeyBackup
{
    [DataMember] public string Path;
    [DataMember] public bool Existed;
}

sealed class RegistryWrite
{
    public string Path;
    public string Name;
    public string Value;
    public RegistryWrite(string path, string name, string value)
    { Path = path; Name = name; Value = value; }
}

static class RegistrationHelper
{
    const string ReleaseClassId = "{D15B9D2C-6A0B-46B9-8581-08959B5FB5F9}";
    const string ReleaseProgId = "AutomAzioneHC.Release.Project";
    const string ReleaseApplicationPath = @"Software\Classes\Applications\AutomAzioneHC.exe";
    const string ThumbnailHandlerId = "{e357fccd-a995-4576-b01f-234630154e96}";
    const string ExpectedArcThumbSha256 = "C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865";
    const string BackupFileName = "installer-registry-backup-v1.json";
    static readonly string[] SupportedImageExtensions =
        { ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".ico", ".avif" };
    const int Schema = 1;
    const int VcRedistMajor = 14;
    const int VcRedistMinor = 52;
    const int VcRedistBuild = 37029;

    [DllImport("shell32.dll", EntryPoint = "SHChangeNotify")]
    static extern void SHChangeNotify(uint eventId, uint flags, IntPtr item1, IntPtr item2);

    static int Main(string[] args)
    {
        try
        {
            if (args.Length == 2 && args[0] == "/install-vc-runtime")
                return InstallVCRedistIfNeeded(args[1]);
            if (args.Length != 2 || (args[0] != "/install" && args[0] != "/uninstall"))
            {
                Console.Error.WriteLine("Uso: RegistrationHelper.exe /install|/uninstall <cartella> oppure /install-vc-runtime <vc_redist.x64.exe>");
                return 64;
            }
            string installPath = Path.GetFullPath(args[1]).TrimEnd(Path.DirectorySeparatorChar);
            if (!Environment.Is64BitProcess) throw new InvalidOperationException("Serve il helper a 64 bit.");
            return args[0] == "/install" ? Install(installPath) : Uninstall(installPath);
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error.Message);
            return 1;
        }
    }

    static int InstallVCRedistIfNeeded(string redistributablePath)
    {
        string fullPath = Path.GetFullPath(redistributablePath);
        if (!File.Exists(fullPath)) throw new FileNotFoundException("Redistributable Visual C++ incluso nell'installer non trovato.", fullPath);
        if (IsVCRedistCurrent()) return 0;

        ProcessStartInfo startInfo = new ProcessStartInfo(fullPath, "/install /passive /norestart")
        {
            UseShellExecute = true,
            Verb = "runas",
            WorkingDirectory = Path.GetDirectoryName(fullPath)
        };
        try
        {
            using (Process process = Process.Start(startInfo))
            {
                if (process == null) throw new InvalidOperationException("Impossibile avviare il redistributable Visual C++.");
                process.WaitForExit();
                if (process.ExitCode != 0 && process.ExitCode != 3010)
                {
                    Console.Error.WriteLine("Installazione Visual C++ terminata con codice " + process.ExitCode + ".");
                    return process.ExitCode;
                }
            }
        }
        catch (Win32Exception error)
        {
            if (error.NativeErrorCode == 1223)
            {
                Console.Error.WriteLine("Installazione del runtime Visual C++ annullata nella richiesta UAC.");
                return 1223;
            }
            throw;
        }

        if (!IsVCRedistCurrent())
        {
            Console.Error.WriteLine("Il runtime Visual C++ richiesto non risulta installato dopo l'operazione.");
            return 1;
        }
        return 0;
    }

    static bool IsVCRedistCurrent()
    {
        using (RegistryKey localMachine = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64))
        using (RegistryKey runtime = localMachine.OpenSubKey(@"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"))
        {
            if (runtime == null || Convert.ToInt32(runtime.GetValue("Installed", 0)) != 1) return false;
            int major, minor, build;
            if (!Int32.TryParse(Convert.ToString(runtime.GetValue("Major")), out major) ||
                !Int32.TryParse(Convert.ToString(runtime.GetValue("Minor")), out minor) ||
                !Int32.TryParse(Convert.ToString(runtime.GetValue("Bld")), out build)) return false;
            return new Version(major, minor, build).CompareTo(
                new Version(VcRedistMajor, VcRedistMinor, VcRedistBuild)) >= 0;
        }
    }

    static List<RegistryWrite> ExpectedWrites(string installPath)
    {
        string exe = Path.Combine(installPath, "AutomAzioneHC.exe");
        string internals = Path.Combine(installPath, "_internal");
        string dll = Path.Combine(internals, "shell_preview", "native", "arcthumb.dll");
        string iconFile = Path.Combine(internals, "assets", "automazionehc.ico");
        string icon = "\"" + iconFile + "\",0";
        string overlay = "\"" + exe + "\",0";
        string openCommand = "\"" + exe + "\" \"%1\"";
        string clsidRoot = @"Software\Classes\CLSID\" + ReleaseClassId + @"\InprocServer32";
        var writes = new List<RegistryWrite>
        {
            new RegistryWrite(@"Software\Classes\" + ReleaseProgId, "", "Progetto AutomAzioneHC (Release)"),
            new RegistryWrite(@"Software\Classes\" + ReleaseProgId + @"\DefaultIcon", "", icon),
            // Windows reads thumbnail TypeOverlay from the associated ProgID.
            new RegistryWrite(@"Software\Classes\" + ReleaseProgId, "TypeOverlay", overlay),
            new RegistryWrite(@"Software\Classes\" + ReleaseProgId + @"\shell\open\command", "", openCommand),
            // Register the executable with Windows Open With for image formats. This does not
            // change UserChoice; the user still chooses whether AutomAzioneHC is the default.
            new RegistryWrite(ReleaseApplicationPath, "FriendlyAppName", "AutomAzioneHC"),
            new RegistryWrite(ReleaseApplicationPath + @"\DefaultIcon", "", icon),
            new RegistryWrite(ReleaseApplicationPath, "TypeOverlay", overlay),
            new RegistryWrite(ReleaseApplicationPath + @"\shell\open\command", "", openCommand),
            new RegistryWrite(@"Software\Classes\.aahc\OpenWithProgids", ReleaseProgId, ""),
            new RegistryWrite(@"Software\Classes\.scontorno\OpenWithProgids", ReleaseProgId, ""),
            new RegistryWrite(clsidRoot, "", dll),
            new RegistryWrite(clsidRoot, "ThreadingModel", "Apartment"),
            new RegistryWrite(@"Software\Classes\.aahc\ShellEx\" + ThumbnailHandlerId, "", ReleaseClassId),
            new RegistryWrite(@"Software\Classes\SystemFileAssociations\.aahc\ShellEx\" + ThumbnailHandlerId, "", ReleaseClassId),
            new RegistryWrite(@"Software\Classes\SystemFileAssociations\.aahc", "TypeOverlay", icon),
        };
        foreach (string extension in SupportedImageExtensions)
            writes.Add(new RegistryWrite(ReleaseApplicationPath + @"\SupportedTypes\" + extension, "", ""));
        return writes;
    }

    static bool IsThumbnailWrite(RegistryWrite write)
    {
        string clsidRoot = @"Software\Classes\CLSID\" + ReleaseClassId + @"\InprocServer32";
        string extensionHandler = @"Software\Classes\.aahc\ShellEx\" + ThumbnailHandlerId;
        string systemHandler = @"Software\Classes\SystemFileAssociations\.aahc\ShellEx\" + ThumbnailHandlerId;
        return String.Equals(write.Path, clsidRoot, StringComparison.OrdinalIgnoreCase) ||
            String.Equals(write.Path, extensionHandler, StringComparison.OrdinalIgnoreCase) ||
            String.Equals(write.Path, systemHandler, StringComparison.OrdinalIgnoreCase);
    }

    static bool IsTypeOverlayWrite(RegistryWrite write)
    {
        return (String.Equals(write.Path, @"Software\Classes\" + ReleaseProgId, StringComparison.OrdinalIgnoreCase) ||
            String.Equals(write.Path, ReleaseApplicationPath, StringComparison.OrdinalIgnoreCase) ||
            String.Equals(write.Path, @"Software\Classes\SystemFileAssociations\.aahc", StringComparison.OrdinalIgnoreCase)) &&
            String.Equals(write.Name, "TypeOverlay", StringComparison.OrdinalIgnoreCase);
    }

    static bool IsImageApplicationWrite(RegistryWrite write)
    {
        return String.Equals(write.Path, ReleaseApplicationPath, StringComparison.OrdinalIgnoreCase) ||
            write.Path.StartsWith(ReleaseApplicationPath + @"\", StringComparison.OrdinalIgnoreCase);
    }

    static bool IsSharedPreviewWrite(RegistryWrite write)
    {
        return IsThumbnailWrite(write) || IsTypeOverlayWrite(write) || IsImageApplicationWrite(write);
    }

    static bool HasConflictingValue(RegistryWrite write)
    {
        RegistryBackupValue existing = ReadValue(write.Path, write.Name);
        return existing.Existed && (!existing.IsString || !String.Equals(existing.Value, write.Value, StringComparison.Ordinal));
    }

    static bool HasBackupValue(RegistrationBackup backup, RegistryWrite write)
    {
        return backup.Values.Any(value =>
            String.Equals(value.Path, write.Path, StringComparison.OrdinalIgnoreCase) &&
            String.Equals(value.Name, write.Name, StringComparison.OrdinalIgnoreCase));
    }

    static void SaveBackupUpdate(string path, RegistrationBackup backup)
    {
        string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            var serializer = new DataContractJsonSerializer(typeof(RegistrationBackup));
            using (FileStream stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                serializer.WriteObject(stream, backup);
                stream.Flush(true);
            }
            if (!File.Exists(path)) throw new FileNotFoundException("Backup del Registro scomparso durante l'aggiornamento.", path);
            File.Replace(temporary, path, null);
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }

    static List<RegistryWrite> AddMissingSharedRegistrations(string backupPath, RegistrationBackup backup,
        List<RegistryWrite> candidates, List<RegistryWrite> writes)
    {
        bool changed = false;
        bool imageApplicationConflict = candidates.Where(IsImageApplicationWrite)
            .Where(candidate => !HasBackupValue(backup, candidate)).Any(HasConflictingValue);
        foreach (RegistryWrite candidate in candidates.Where(IsSharedPreviewWrite))
        {
            if (HasBackupValue(backup, candidate)) continue;
            if (IsImageApplicationWrite(candidate) && imageApplicationConflict) continue;

            RegistryBackupValue previous = ReadValue(candidate.Path, candidate.Name);
            if (previous.Existed && (!previous.IsString || !String.Equals(previous.Value, candidate.Value, StringComparison.Ordinal)))
                continue;

            backup.Values.Add(new RegistryValueBackup
            {
                Path = candidate.Path,
                Name = candidate.Name,
                Expected = candidate.Value,
                Existed = previous.Existed,
                PreviousValue = previous.Value
            });
            writes.Add(candidate);
            changed = true;
        }

        if (!changed) return writes;

        Dictionary<string, bool> previousKeys = backup.Keys.ToDictionary(key => key.Path, key => key.Existed, StringComparer.OrdinalIgnoreCase);
        backup.Keys = ExpectedKeys(writes).Select(path =>
        {
            bool existed;
            if (!previousKeys.TryGetValue(path, out existed)) existed = RegistryKeyExists(path);
            return new RegistryKeyBackup { Path = path, Existed = existed };
        }).ToList();
        SaveBackupUpdate(backupPath, backup);
        return writes;
    }

    static List<RegistryWrite> SelectInstallWrites(List<RegistryWrite> candidates)
    {
        List<RegistryWrite> thumbnailWrites = candidates.Where(IsThumbnailWrite).ToList();
        bool preserveExistingThumbnailHandler = thumbnailWrites.Any(HasConflictingValue);
        bool preserveExistingImageApplication = candidates.Where(IsImageApplicationWrite).Any(HasConflictingValue);
        return candidates.Where(write =>
            !(preserveExistingThumbnailHandler && IsThumbnailWrite(write)) &&
            !(preserveExistingImageApplication && IsImageApplicationWrite(write)) &&
            !(IsTypeOverlayWrite(write) && HasConflictingValue(write))).ToList();
    }

    static string BackupPath()
    {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (String.IsNullOrWhiteSpace(local)) throw new InvalidOperationException("LOCALAPPDATA non disponibile.");
        return Path.Combine(local, "AutomAzioneHC", BackupFileName);
    }

    static List<string> ExpectedKeys(IEnumerable<RegistryWrite> writes)
    {
        var keys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (RegistryWrite write in writes)
        {
            string path = write.Path;
            while (!String.IsNullOrEmpty(path))
            {
                keys.Add(path);
                int separator = path.LastIndexOf('\\');
                if (separator <= 0) break;
                path = path.Substring(0, separator);
            }
        }
        return keys.OrderBy(item => item, StringComparer.OrdinalIgnoreCase).ToList();
    }

    static bool RegistryKeyExists(string path)
    {
        using (RegistryKey key = Registry.CurrentUser.OpenSubKey(path, false)) return key != null;
    }

    static RegistryBackupValue ReadValue(string path, string name)
    {
        using (RegistryKey key = Registry.CurrentUser.OpenSubKey(path, false))
        {
            if (key == null || !key.GetValueNames().Contains(name, StringComparer.OrdinalIgnoreCase))
                return new RegistryBackupValue { Existed = false, Value = null };
            RegistryValueKind kind = key.GetValueKind(name);
            if (kind != RegistryValueKind.String)
                return new RegistryBackupValue { Existed = true, IsString = false, Value = null };
            return new RegistryBackupValue
            {
                Existed = true,
                IsString = true,
                Value = (string)key.GetValue(name, null, RegistryValueOptions.DoNotExpandEnvironmentNames)
            };
        }
    }

    static RegistrationBackup LoadBackup(string path)
    {
        var info = new FileInfo(path);
        if (info.Length > 1024 * 1024) throw new InvalidDataException("Backup del Registro troppo grande.");
        var serializer = new DataContractJsonSerializer(typeof(RegistrationBackup));
        using (FileStream stream = File.OpenRead(path))
            return serializer.ReadObject(stream) as RegistrationBackup;
    }

    static void SaveBackup(string path, RegistrationBackup backup)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            var serializer = new DataContractJsonSerializer(typeof(RegistrationBackup));
            using (FileStream stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                serializer.WriteObject(stream, backup);
                stream.Flush(true);
            }
            if (File.Exists(path)) throw new IOException("Il backup del Registro esiste già.");
            File.Move(temporary, path);
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }

    static List<RegistryWrite> ValidateBackup(RegistrationBackup backup, string installPath, List<RegistryWrite> candidates)
    {
        if (backup == null || backup.SchemaVersion != Schema ||
            !String.Equals(backup.InstallPath, installPath, StringComparison.OrdinalIgnoreCase) ||
            backup.Values == null || backup.Keys == null || backup.Values.Count > candidates.Count)
            throw new InvalidDataException("Backup del Registro AutomAzioneHC non valido; nessun valore è stato modificato.");

        List<RegistryWrite> writes = new List<RegistryWrite>();
        foreach (RegistryValueBackup saved in backup.Values)
        {
            RegistryWrite expected = candidates.SingleOrDefault(write =>
                String.Equals(write.Path, saved.Path, StringComparison.OrdinalIgnoreCase) &&
                String.Equals(write.Name, saved.Name, StringComparison.OrdinalIgnoreCase));
            if (expected == null || !String.Equals(saved.Expected, expected.Value, StringComparison.Ordinal) ||
                writes.Any(write => String.Equals(write.Path, expected.Path, StringComparison.OrdinalIgnoreCase) &&
                    String.Equals(write.Name, expected.Name, StringComparison.OrdinalIgnoreCase)) ||
                (saved.Existed && saved.PreviousValue == null))
                throw new InvalidDataException("Backup del Registro incompleto o modificato; nessun valore è stato modificato.");
            writes.Add(expected);
        }

        foreach (RegistryWrite required in candidates.Where(write => !IsSharedPreviewWrite(write)))
            if (!writes.Any(write => String.Equals(write.Path, required.Path, StringComparison.OrdinalIgnoreCase) &&
                String.Equals(write.Name, required.Name, StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("Backup del Registro privo delle registrazioni essenziali; nessun valore è stato modificato.");

        int thumbnailCount = candidates.Count(IsThumbnailWrite);
        int savedThumbnailCount = writes.Count(IsThumbnailWrite);
        if (savedThumbnailCount != 0 && savedThumbnailCount != thumbnailCount)
            throw new InvalidDataException("Backup anteprima incompleto; nessun valore è stato modificato.");

        List<string> keys = ExpectedKeys(writes);
        if (backup.Keys.Count != keys.Count || backup.Keys.Select(key => key.Path).Distinct(StringComparer.OrdinalIgnoreCase).Count() != keys.Count || keys.Any(path => !backup.Keys.Any(key =>
            String.Equals(key.Path, path, StringComparison.OrdinalIgnoreCase))))
            throw new InvalidDataException("Elenco chiavi del backup non valido; nessun valore è stato modificato.");
        return writes;
    }

    static string Sha256(string path)
    {
        using (var stream = File.OpenRead(path))
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "");
    }

    static void VerifyInstallFiles(string installPath)
    {
        string exe = Path.Combine(installPath, "AutomAzioneHC.exe");
        string dll = Path.Combine(installPath, "_internal", "shell_preview", "native", "arcthumb.dll");
        string icon = Path.Combine(installPath, "_internal", "assets", "automazionehc.ico");
        foreach (string file in new[] { exe, dll, icon })
            if (!File.Exists(file)) throw new FileNotFoundException("File necessario all'associazione non trovato.", file);
        if (!String.Equals(Sha256(dll), ExpectedArcThumbSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("ArcThumb non corrisponde al binario verificato v0.12.0.");
    }

    static int Install(string installPath)
    {
        VerifyInstallFiles(installPath);
        List<RegistryWrite> candidates = ExpectedWrites(installPath);
        List<RegistryWrite> writes;
        string backupPath = BackupPath();
        RegistrationBackup backup;
        if (File.Exists(backupPath))
        {
            backup = LoadBackup(backupPath);
            writes = ValidateBackup(backup, installPath, candidates);
            writes = AddMissingSharedRegistrations(backupPath, backup, candidates, writes);
        }
        else
        {
            writes = SelectInstallWrites(candidates);
            foreach (RegistryWrite write in writes)
            {
                RegistryBackupValue existing = ReadValue(write.Path, write.Name);
                if (existing.Existed && (!existing.IsString || !String.Equals(existing.Value, write.Value, StringComparison.Ordinal)))
                    throw new InvalidOperationException("Conflitto nella registrazione HKCU\\" + write.Path + "; nessun valore è stato modificato.");
            }
            backup = new RegistrationBackup
            {
                SchemaVersion = Schema,
                InstallPath = installPath,
                Values = writes.Select(write =>
                {
                    RegistryBackupValue old = ReadValue(write.Path, write.Name);
                    return new RegistryValueBackup
                    {
                        Path = write.Path, Name = write.Name, Expected = write.Value,
                        Existed = old.Existed, PreviousValue = old.Value
                    };
                }).ToList(),
                Keys = ExpectedKeys(writes).Select(path => new RegistryKeyBackup
                { Path = path, Existed = RegistryKeyExists(path) }).ToList()
            };
            SaveBackup(backupPath, backup);
        }

        try
        {
            foreach (RegistryWrite write in writes)
            {
                RegistryBackupValue current = ReadValue(write.Path, write.Name);
                if (current.Existed && (!current.IsString || !String.Equals(current.Value, write.Value, StringComparison.Ordinal)))
                    throw new InvalidOperationException("La registrazione HKCU\\" + write.Path + " è cambiata; nessun valore è stato sovrascritto.");
            }
            foreach (RegistryWrite write in writes)
            {
                using (RegistryKey key = Registry.CurrentUser.CreateSubKey(write.Path))
                {
                    if (key == null) throw new UnauthorizedAccessException("Impossibile creare HKCU\\" + write.Path + ".");
                    key.SetValue(write.Name, write.Value, RegistryValueKind.String);
                }
            }
        }
        catch
        {
            RestoreMatchingValues(backup, writes, false);
            throw;
        }
        SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);
        return 0;
    }

    static bool RestoreMatchingValues(RegistrationBackup backup, List<RegistryWrite> writes, bool cleanupKeys)
    {
        bool changed = false;
        foreach (RegistryWrite write in writes)
        {
            RegistryBackupValue current = ReadValue(write.Path, write.Name);
            if (!current.Existed || !current.IsString || !String.Equals(current.Value, write.Value, StringComparison.Ordinal))
            {
                changed = true;
                continue;
            }
            RegistryValueBackup old = backup.Values.Single(value =>
                String.Equals(value.Path, write.Path, StringComparison.OrdinalIgnoreCase) &&
                String.Equals(value.Name, write.Name, StringComparison.OrdinalIgnoreCase));
            using (RegistryKey key = Registry.CurrentUser.OpenSubKey(write.Path, true))
            {
                if (key == null) continue;
                if (old.Existed) key.SetValue(write.Name, old.PreviousValue, RegistryValueKind.String);
                else key.DeleteValue(write.Name, false);
            }
        }
        if (cleanupKeys)
        {
            foreach (RegistryKeyBackup state in backup.Keys.OrderByDescending(item => item.Path.Length))
            {
                if (state.Existed) continue;
                using (RegistryKey key = Registry.CurrentUser.OpenSubKey(state.Path, false))
                {
                    if (key == null) continue;
                    if (key.GetValueNames().Length != 0 || key.GetSubKeyNames().Length != 0) continue;
                }
                try { Registry.CurrentUser.DeleteSubKey(state.Path, false); }
                catch (ArgumentException) { }
            }
        }
        return changed;
    }

    static int Uninstall(string installPath)
    {
        string backupPath = BackupPath();
        if (!File.Exists(backupPath)) throw new FileNotFoundException("Backup per-user delle associazioni non trovato; il programma non è stato rimosso.", backupPath);
        List<RegistryWrite> candidates = ExpectedWrites(installPath);
        RegistrationBackup backup = LoadBackup(backupPath);
        List<RegistryWrite> writes = ValidateBackup(backup, installPath, candidates);
        bool changed = RestoreMatchingValues(backup, writes, true);
        SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);
        if (changed)
        {
            Console.Error.WriteLine("Alcuni valori del Registro erano stati modificati dopo l'installazione e sono stati lasciati intatti. Backup conservato: " + backupPath);
            return 2;
        }
        File.Delete(backupPath);
        return 0;
    }
}

sealed class RegistryBackupValue
{
    public bool Existed;
    public bool IsString;
    public string Value;
}
