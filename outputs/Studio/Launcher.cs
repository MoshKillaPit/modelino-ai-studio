using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
class Modelino {
 [STAThread] static void Main(string[] args) {
  string dir=AppDomain.CurrentDomain.BaseDirectory;
  string app=Path.Combine(dir,"Studio");
  string env=Path.GetFullPath(Path.Combine(dir,@"..\work\env\Scripts\pythonw.exe"));
  try {
#if SETUP
   if(args.Length==0 && MessageBox.Show("Установка в текущую папку. Для нового ПК нужны Windows x64, Python 3.12, Git, NVIDIA 16 ГБ и около 35 ГБ места. Будут загружены зависимости, Blender и веса (около 19 ГБ). Создать ярлык на рабочем столе?","Modelino AI Studio",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
   var setup=new ProcessStartInfo("python","-X utf8 install.py");
   setup.WorkingDirectory=app;
   var proc=Process.Start(setup);proc.WaitForExit();
   if(proc.ExitCode!=0)throw new Exception("Проверьте журнал work/install.log");
   if(args.Length>0)return;
#else
   if(!File.Exists(env))throw new Exception("Запустите Modelino Setup.exe в этой папке.");
#endif
   var start=new ProcessStartInfo(env,"-X utf8 studio.py");
   start.WorkingDirectory=app;
   start.UseShellExecute=false;
   Process.Start(start);
  } catch(Exception e){MessageBox.Show(e.Message,"Modelino AI Studio");}
 }
}
