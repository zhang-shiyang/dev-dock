using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;

namespace DevDockLauncher
{
    internal static class Program
    {
        private const string WindowTitle = "DevDock";
        private const string AppUserModelId = "DevDock.Desktop.App.1";
        private const int SW_SHOW = 5;
        private const int SW_RESTORE = 9;

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        private static extern IntPtr FindWindowW(string lpClassName, string lpWindowName);

        [DllImport("user32.dll")]
        private static extern bool IsIconic(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        private static extern int SetCurrentProcessExplicitAppUserModelID(string AppID);

        private static bool FocusExistingWindow()
        {
            IntPtr hwnd = FindWindowW(null, WindowTitle);
            if (hwnd == IntPtr.Zero)
            {
                return false;
            }
            ShowWindow(hwnd, IsIconic(hwnd) ? SW_RESTORE : SW_SHOW);
            SetForegroundWindow(hwnd);
            return true;
        }

        [STAThread]
        private static void Main()
        {
            // Strict single-instance: if DevDock window is already open, just bring it to front!
            if (FocusExistingWindow())
            {
                return;
            }

            try
            {
                SetCurrentProcessExplicitAppUserModelID(AppUserModelId);
            }
            catch
            {
            }

            string appDir = AppDomain.CurrentDomain.BaseDirectory;
            string pythonw = Path.Combine(appDir, ".venv", "Scripts", "pythonw.exe");
            string python = Path.Combine(appDir, ".venv", "Scripts", "python.exe");
            string exe = File.Exists(pythonw) ? pythonw : (File.Exists(python) ? python : "pythonw.exe");

            ProcessStartInfo psi = new ProcessStartInfo
            {
                FileName = exe,
                Arguments = "desktop_app.py",
                WorkingDirectory = appDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };
            Process.Start(psi);
        }
    }
}
