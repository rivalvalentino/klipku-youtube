/* KlipKu.exe terpasang: menjalankan script aplikasi di folder yang sama. */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

int wmain(void) {
    SetConsoleTitleW(L"KlipKu - Ambil Klip Video YouTube");
    wchar_t exePath[MAX_PATH];
    GetModuleFileNameW(NULL, exePath, MAX_PATH);
    wchar_t *slash = wcsrchr(exePath, L'\\');
    if (slash) *slash = L'\0';
    wchar_t cmd[4096];
    swprintf(cmd, 4096,
             L"powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
             L"\"%ls\\Jalankan-KlipKu.ps1\"", exePath);
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL,
                        exePath, &si, &pi)) {
        wprintf(L"Gagal menjalankan KlipKu.\n");
        system("pause");
        return 1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    if (code != 0) {
        wprintf(L"\nKlipKu berhenti dengan error. Kirim tangkapan layar jendela ini untuk dibantu.\n");
        system("pause");
    }
    return (int)code;
}
