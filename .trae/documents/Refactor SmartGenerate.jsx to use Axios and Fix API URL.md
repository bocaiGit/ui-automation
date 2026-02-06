I will refactor the frontend code to use `axios` instead of `fetch`, which will also allow us to fix the incorrect API URL that was likely causing 404/500 errors.

1.  **Modify `frontend/src/pages/smart-test/SmartGenerate.jsx`**:
    *   Import `axios`.
    *   Replace the `fetch` API call with `axios.post`.
    *   **Crucial Fix**: Update the request URL from `http://127.0.0.1:8000/api/test/smart-test` to `http://127.0.0.1:8000/api/smart-test` (removing the extra `/test` segment which matches the backend configuration).
    *   Implement `onDownloadProgress` to handle the streaming response (Server-Sent Events) logic that was previously handled by `response.body.getReader()`.
    *   Ensure the authentication token is passed in the headers.

Note: The backend `run_smart_test` function currently appears to return a simple JSON object rather than a stream. The updated frontend code will support streaming (for future compatibility) but will also handle the current JSON response gracefully (though no logs will appear if the backend doesn't send SSE-formatted data).