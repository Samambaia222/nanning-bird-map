/*
 * BirdMap.exe —— 南宁城市观鸟地图的 Windows 启动器。
 *
 * 作用：用安装目录内自带的 Python 解释器启动 app\main.py，避免依赖用户机器上
 * 已安装的 Python。程序本身只做一件事：拼出 pythonw.exe 与脚本的绝对路径后
 * 调用 CreateProcess，若失败则弹出提示框。
 */

#include <windows.h>

#define MAX_PATH_LONG 1024

int WINAPI WinMain(HINSTANCE instance, HINSTANCE prev_instance, LPSTR command_line, int show) {
    wchar_t exe_path[MAX_PATH_LONG];
    wchar_t python_exe[MAX_PATH_LONG];
    wchar_t script[MAX_PATH_LONG];
    wchar_t cmdline[MAX_PATH_LONG * 2];
    wchar_t *slash;
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;

    (void)instance;
    (void)prev_instance;
    (void)command_line;
    (void)show;

    if (GetModuleFileNameW(NULL, exe_path, MAX_PATH_LONG) == 0) {
        MessageBoxW(NULL, L"无法获取程序所在目录。", L"南宁城市观鸟地图", MB_ICONERROR);
        return 1;
    }
    slash = wcsrchr(exe_path, L'\\');
    if (slash != NULL) {
        *slash = L'\0';
    }

    wsprintfW(python_exe, L"%ls\\python\\pythonw.exe", exe_path);
    wsprintfW(script, L"%ls\\app\\main.py", exe_path);
    wsprintfW(cmdline, L"\"%ls\" \"%ls\"", python_exe, script);

    ZeroMemory(&startup, sizeof(startup));
    startup.cb = sizeof(startup);
    ZeroMemory(&process, sizeof(process));

    if (!CreateProcessW(python_exe, cmdline, NULL, NULL, FALSE, 0, NULL, exe_path, &startup, &process)) {
        MessageBoxW(
            NULL,
            L"启动失败：安装目录下的 python\\pythonw.exe 或 app\\main.py 不存在。\n请重新运行安装程序。",
            L"南宁城市观鸟地图",
            MB_ICONERROR
        );
        return 1;
    }

    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
