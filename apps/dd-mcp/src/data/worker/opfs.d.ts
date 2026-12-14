// OPFS's rename, which TypeScript's lib does not declare yet. Chromium has it for OPFS files;
// where it is missing, the worker copies instead, so it is optional here.
interface FileSystemHandle {
  move?: (destination: FileSystemDirectoryHandle, name: string) => Promise<undefined>;
}
