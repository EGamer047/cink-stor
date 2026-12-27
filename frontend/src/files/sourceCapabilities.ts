import type {Connection} from "./Directories";

export function canWriteSource(source?:Connection) {
 return !!source && (source.writable ?? ["sftp","smb","webdav"].includes(source.protocol));
}
export function isCloudSource(source?:Connection) {
 return !!source && ["gdrive","onedrive","mega","s3"].includes(source.protocol);
}
