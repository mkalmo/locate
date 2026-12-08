export type QueryParams = Record<string, string | string[] | undefined>;

// Calls the API. Resolves with the parsed JSON response; rejects with an
// Error carrying the server's error message for non-2xx responses.
export async function apiCall(cmd: string, method: string = 'GET', body: any = null,
                              queryParams: QueryParams = {}) {
    let url = `api.py?cmd=${encodeURIComponent(cmd)}`;
    Object.entries(queryParams).forEach(([key, value]) => {
        const values = Array.isArray(value) ? value : value === undefined ? [] : [value];
        values.forEach(v => {
            url += `&${encodeURIComponent(key)}=${encodeURIComponent(v)}`;
        });
    });

    const options: RequestInit = { method };
    if (body !== null) {
        options.headers = { 'Content-Type': 'application/json' };
        options.body = JSON.stringify(body);
    }

    let response: Response;
    try {
        response = await fetch(url, options);
    } catch (error: any) {
        throw new Error(`Could not reach the server: ${error.message}`);
    }

    let data: any = null;
    try {
        data = await response.json();
    } catch {
        // Not JSON, e.g. an error page from the web server.
    }

    if (!response.ok) {
        const message = data && data.error ? data.error : `HTTP ${response.status}`;
        throw new Error(message);
    }
    return data;
}
