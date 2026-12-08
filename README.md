# File Organizer

A Windows desktop app that previews file moves and groups files into Microsoft 365, Images, Documents, Archives, Media, Code and Data, Installers, and Other.

## Use

Download `FileOrganizer.exe` from Releases. Select a drive or folder, review the preview, and choose **Organize files**. **Images only** limits the operation to images. The app can consolidate files from folders named after their extensions, such as `DOCX` or `PNG`. It preserves both files when names collide.

## Develop

Install Python 3.13 with Tkinter and run:

```powershell
py file_organizer.py
```

## Publish a new version

After committing and pushing changes, create and push a version tag. Use a new version for each release.

```powershell
git tag v1.0.0
git push origin v1.0.0
```

GitHub Actions builds a standalone Windows x64 executable with PyInstaller and attaches it to the release.
