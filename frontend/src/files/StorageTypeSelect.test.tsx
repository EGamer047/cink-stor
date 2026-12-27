import {renderToStaticMarkup} from "react-dom/server";
import {describe, expect, it} from "vitest";
import {StorageTypeSelect, storageTypes} from "./StorageTypeSelect";

describe("storage type selector",()=>{
 it("includes every supported source and displays the selected provider",()=>{
  expect(storageTypes.map(s=>s.id)).toEqual(["sftp","ftp","webdav","smb","ftps","gdrive","onedrive","mega","s3"]);
  const html=renderToStaticMarkup(<StorageTypeSelect value="onedrive" onChange={()=>{}}/>);
  expect(html).toContain("Microsoft OneDrive");
  expect(html).toContain('aria-expanded="false"');
  expect(html).toContain('aria-haspopup="listbox"');
  expect(html).toContain("<svg");
 });
});
