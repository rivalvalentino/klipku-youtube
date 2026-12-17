/* KlipKu.exe - peluncur satu klik untuk Windows.
   Mengekstrak paket KlipKu ke %LOCALAPPDATA%\KlipKu lalu menjalankan
   script penyiapnya (jalan pertama mengunduh Python/yt-dlp/FFmpeg). */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include "payload.h"

static int run_and_wait(wchar_t *command, const wchar_t *workdir) {
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    if (!CreateProcessW(NULL, command, NULL, NULL, FALSE, 0, NULL,
                        workdir, &si, &pi)) {
        return -1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return (int)code;
}

int wmain(void) {
    SetConsoleTitleW(L"KlipKu - Ambil Klip Video YouTube");
    wchar_t local[MAX_PATH];
    DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", local, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        wcscpy(local, L".");
    }
    wchar_t target[MAX_PATH], zipPath[MAX_PATH], script[MAX_PATH];
    swprintf(target, MAX_PATH, L"%ls\\KlipKu", local);
    swprintf(zipPath, MAX_PATH, L"%ls\\paket-klipku.zip", target);
    swprintf(script, MAX_PATH, L"%ls\\Jalankan-KlipKu.ps1", target);
    CreateDirectoryW(target, NULL);

    FILE *f = _wfopen(zipPath, L"wb");
    if (!f) {
        wprintf(L"Gagal menulis paket KlipKu ke %ls\n", target);
        system("pause");
        return 1;
    }
    fwrite(payload_zip, 1, payload_zip_len, f);
    fclose(f);

    wchar_t cmd[4096];
    swprintf(cmd, 4096,
             L"powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "
             L"\"Expand-Archive -LiteralPath '%ls' -DestinationPath '%ls' -Force\"",
             zipPath, target);
    if (run_and_wait(cmd, target) != 0) {
        wprintf(L"Gagal mengekstrak paket KlipKu.\n");
        system("pause");
        return 1;
    }
    DeleteFileW(zipPath);

    swprintf(cmd, 4096,
             L"powershell.exe -NoProfile -ExecutionPolicy Bypass -File \"%ls\"",
             script);
    int code = run_and_wait(cmd, target);
    if (code != 0) {
        wprintf(L"\nKlipKu berhenti dengan error. Kirim tangkapan layar jendela ini untuk dibantu.\n");
        system("pause");
    }
    return code;
}
