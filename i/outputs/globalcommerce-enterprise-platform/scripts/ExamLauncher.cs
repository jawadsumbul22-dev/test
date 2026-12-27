using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

// Local launcher only: no uploads, volume deletion, or credential collection.
internal class ExamLauncher : Form
{
    readonly string folder = AppDomain.CurrentDomain.BaseDirectory;
    readonly string project;
    readonly TextBox status = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill };
    readonly FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 130, Padding = new Padding(8) };
    string docker;
    ExamLauncher()
    {
        string config = Path.Combine(folder, "project-path.txt");
        project = File.Exists(config) ? File.ReadAllText(config).Trim() : "";
        Text = "Jawad Ahmad | GlobalCommerce Exam";
        Width = 780; Height = 480; StartPosition = FormStartPosition.CenterScreen;
        Controls.Add(status); Controls.Add(buttons);
        Add("Start project", () => RunAsync(false, false));
        Add("Prepare / rebuild", () => {
            if (MessageBox.Show("Rebuild the local app from source? This may take several minutes and need internet. Your database is preserved.", "Prepare before exam day", MessageBoxButtons.YesNo) == DialogResult.Yes) RunAsync(true, false);
        });
        Add("Stop project", () => {
            if (MessageBox.Show("Stop this project's services? Saved data will be preserved.", "Stop project", MessageBoxButtons.YesNo) == DialogResult.Yes) RunAsync(false, true);
        });
        Add("Open website", () => Open("http://localhost:3000"));
        Add("Presentation", () => Open(Path.Combine(folder, "GlobalCommerce-Final-Presentation-Jawad-Ahmad.pptx")));
        Add("PDF backup", () => Open(Path.Combine(folder, "GlobalCommerce-Final-Presentation-Jawad-Ahmad.pdf")));
        Add("18 diagrams", () => Open(Path.Combine(folder, "diagrams", "index.html")));
        Add("Grafana", () => Open("http://localhost:3001"));
        Add("Prometheus", () => Open("http://localhost:9090"));
        Log("Before exam day: click Prepare / rebuild once and rehearse.\r\nOn exam day: click Start project. No commands needed.\r\nDocker Desktop must be installed. Keep the original project folder in place.\r\nLogin: admin@globalcommerce.local / Admin123!\r\nNothing is uploaded. Closing this window does not stop the project.");
    }
    void Add(string label, Action action) {
        var b = new Button { Text = label, AutoSize = true, Height = 34, Margin = new Padding(5) };
        b.Click += (s,e) => action(); buttons.Controls.Add(b);
    }
    void Open(string target) {
        try { Process.Start(new ProcessStartInfo(target) { UseShellExecute = true }); }
        catch (Exception ex) { MessageBox.Show(ex.Message, "Cannot open"); }
    }
    void Log(string line) {
        if (IsDisposed) return;
        if (InvokeRequired) { BeginInvoke(new Action<string>(Log), line); return; }
        status.AppendText(line + Environment.NewLine);
        try { File.AppendAllText(Path.Combine(folder, "launcher.log"), DateTime.Now.ToString("s") + " " + line + Environment.NewLine); } catch { }
    }
    string LocateDocker() {
        string[] paths = {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Docker", "Docker", "resources", "bin", "docker.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "DockerDesktop", "resources", "bin", "docker.exe")
        };
        foreach (string p in paths) if (File.Exists(p)) return p;
        foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';')) {
            try { string p = Path.Combine(dir.Trim('"'), "docker.exe"); if (File.Exists(p)) return p; } catch { }
        }
        throw new Exception("Docker CLI was not found. Install Docker Desktop first.");
    }
    int Command(string arguments, int timeoutSeconds, bool quiet) {
        var info = new ProcessStartInfo(docker, arguments) { WorkingDirectory = project, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
        using (var p = new Process { StartInfo = info }) {
            p.OutputDataReceived += (s,e) => { if (!quiet && e.Data != null) Log(e.Data); };
            p.ErrorDataReceived += (s,e) => { if (!quiet && e.Data != null) Log(e.Data); };
            p.Start(); p.BeginOutputReadLine(); p.BeginErrorReadLine();
            if (!p.WaitForExit(timeoutSeconds * 1000)) {
                try { p.Kill(); } catch { }
                throw new Exception("Docker command timed out. Inspect Docker Desktop before retrying; a background build may still be finishing.");
            }
            p.WaitForExit(); return p.ExitCode;
        }
    }
    bool EngineReady() { try { return Command("info --format {{.ServerVersion}}", 10, true) == 0; } catch { return false; } }
    void EnsureEngine() {
        if (EngineReady()) return;
        Log("Starting Docker Desktop. Waiting for its Linux engine...");
        string[] paths = {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "DockerDesktop", "Docker Desktop.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Docker", "Docker", "Docker Desktop.exe")
        };
        bool found = false;
        foreach (string p in paths) if (File.Exists(p)) {
            Process.Start(new ProcessStartInfo(p) { UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden }); found = true; break;
        }
        if (!found) throw new Exception("Open Docker Desktop manually, then click Start project again.");
        DateTime deadline = DateTime.UtcNow.AddMinutes(4);
        while (DateTime.UtcNow < deadline) { Thread.Sleep(3000); if (EngineReady()) return; }
        throw new Exception("Docker is not ready. Open Docker Desktop and resolve any WSL, virtualization or sign-in/setup message, then retry.");
    }
    async void RunAsync(bool rebuild, bool stop) {
        buttons.Enabled = false;
        try {
            await Task.Run(() => {
                if (!File.Exists(Path.Combine(project, "docker-compose.yml"))) throw new Exception("Project folder not found. Update project-path.txt beside this launcher to the full original project folder.");
                docker = LocateDocker();
                if (stop) {
                    if (!EngineReady()) { Log("Docker is not running. No stop command was needed."); return; }
                    if (Command("compose stop", 180, false) != 0) throw new Exception("Stop failed. See messages above.");
                    Log("Project stopped. Database preserved."); return;
                }
                EnsureEngine();
                if (rebuild) {
                    Log("Building project. Please keep this window open...");
                    if (Command("compose build", 3600, false) != 0) throw new Exception("Build failed. See messages above. Your saved data has not been reset.");
                }
                Log("Starting services...");
                if (Command("compose up -d --wait --wait-timeout 180", 1200, false) != 0) throw new Exception("Startup failed. Check Docker Desktop and the messages above.");
                DateTime deadline = DateTime.UtcNow.AddMinutes(2);
                while (DateTime.UtcNow < deadline) {
                    try {
                        var request = (HttpWebRequest)WebRequest.Create("http://localhost:3000"); request.Timeout = 5000;
                        using (var response = (HttpWebResponse)request.GetResponse()) {
                            if ((int)response.StatusCode >= 200 && (int)response.StatusCode < 400) { Log("Website ready. Opening your browser."); BeginInvoke(new Action(() => Open("http://localhost:3000"))); return; }
                        }
                    } catch (WebException) { }
                    Thread.Sleep(2000);
                }
                throw new Exception("Services started but the website has not responded yet. Check Docker Desktop before presenting.");
            });
        } catch (Exception ex) { Log("ERROR: " + ex.Message); MessageBox.Show(ex.Message, "Action needed"); }
        finally { buttons.Enabled = true; }
    }
    [STAThread] static void Main() {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        using (var mutex = new Mutex(false, "Local\\GlobalCommerceExamLauncher")) {
            bool acquired; try { acquired = mutex.WaitOne(0); } catch (AbandonedMutexException) { acquired = true; }
            if (!acquired) { MessageBox.Show("The exam launcher is already open. Switch to its window."); return; }
            try { Application.Run(new ExamLauncher()); } finally { mutex.ReleaseMutex(); }
        }
    }
}
