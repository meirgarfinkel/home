// SPDX-License-Identifier: Apache-2.0
// The JSON requests and file uploads every home app's page makes, once (the apps import these).

/** The server's own words when it says why (its `detail`), else the path and the status. */
async function failure(path: string, response: Response): Promise<Error> {
  const detail = await response
    .json()
    .then((b: { detail?: unknown }) => (typeof b?.detail === "string" ? b.detail : ""))
    .catch(() => "");
  return new Error(detail || `${path}: ${response.status}`);
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw await failure(path, response);
  return (await response.json()) as T;
}

/** A request with a JSON body (when given) and a JSON answer. */
export async function sendJson<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
  if (!response.ok) throw await failure(path, response);
  return (await response.json()) as T;
}

/** A file sent as the raw request body, with onProgress (0 to 1) as it goes up. Resolves to the JSON answer. */
export function uploadFile<T>(path: string, file: File, onProgress: (fraction: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", path);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      if (xhr.status < 300) return resolve(JSON.parse(xhr.responseText) as T);
      reject(new Error(JSON.parse(xhr.responseText)?.detail ?? `${path}: ${xhr.status}`));
    };
    xhr.onerror = () => reject(new Error(`The upload to ${path} didn't reach the server.`));
    xhr.send(file);
  });
}
