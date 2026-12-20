GitHub Gists API
A small web API, written in Python with FastAPI. Ask it for a GitHub username and it returns that user's public gists.
```
GET http://localhost:8080/<username>
```
________________________________________
What you need
Option A: Docker
Option B: Python 3.10 or newer
Nothing is installed globally. Option B installs into a local `.venv` folder inside the project.
________________________________________
Option A: Run with Docker
Step 1: Build the image
```sh
docker build -t gists-api .
```
Step 2: Start the container
```sh
docker run --rm -p 8080:8080 gists-api
```
Step 3: Try it. Open http://localhost:8080/octocat in your browser.
Press `Ctrl + C` to stop.
________________________________________
Option B: Run with Python
Run every command from the project folder.
Step 1: Create a virtual environment
```sh
python -m venv .venv
```
Step 2: Activate it. Use the line for your terminal:
Terminal
Command
Windows PowerShell
`.\.venv\Scripts\Activate.ps1`
Windows Git Bash
`source .venv/Scripts/activate`
macOS / Linux
`source .venv/bin/activate`
Your prompt should now start with `(.venv)`.
Step 3: Install the libraries
```sh
python -m pip install -r requirements-dev.txt
```
Step 4: Start the server
```sh
python -m uvicorn app.main:app --port 8080 --reload
```
You should see: `Uvicorn running on http://127.0.0.1:8080`
Step 5: Try it. Open http://localhost:8080/octocat in your browser.
Press `Ctrl + C` to stop.
________________________________________
How to use the API
Endpoints
Endpoint
What it does
`GET /<username>`
Lists the user's public gists
`GET /<username>?page=2&per_page=5`
The same list, one page at a time (`per_page` is 1–100, default 30)
`GET /health`
Shows whether the server is running
`GET /docs`
Interactive documentation where you can try each call
Example response: `GET /octocat`
```json
[
{
"id": "6cad326836d38bd3a7ae",
"description": "Hello world!",
"url": "https://gist.github.com/octocat/6cad326836d38bd3a7ae",
"files": ["hello_world.rb"],
"created_at": "2014-10-01T16:19:34Z"
}
]
```
Status codes
Code
Meaning
`200`
Success, returns the list of gists (possibly empty after page 1)
`404`
User not found (unknown account or no public gists on page 1)
`422`
Invalid input, e.g. `bad_name!` or `per_page=500`
`502`
GitHub returned an error, e.g. the rate limit was reached
`503`
GitHub could not be reached
________________________________________
How to test the API by hand, one call at a time
Start the server first (Option A or B above), then open each link in your browser.
#
Test
Open this
Expected result
1
Server is running
http://localhost:8080/health
`{"status":"ok"}`
2
List gists
http://localhost:8080/octocat
List of gists
3
Pagination
http://localhost:8080/octocat?page=2&per_page=2
2 gists from page 2
4
Unknown user or user with no public gists
http://localhost:8080/this-user-does-not-exist-xyz
404 `User not found`
5
Empty page
http://localhost:8080/octocat?page=999
`200 []` (no gists on that page)
6
Invalid username
http://localhost:8080/bad_name!
422 error
7
`per_page` too big
http://localhost:8080/octocat?per_page=500
422 error
Other ways to call the API:
Interactive docs: open http://localhost:8080/docs, click an endpoint, then Try it out, then Execute.
Command line: `curl -i http://localhost:8080/octocat`. In PowerShell, type `curl.exe` instead of `curl`.
________________________________________
How to run the automated tests
Activate the virtual environment first (Option B, Step 2). The server does not need to be running.
Run all tests
```sh
python -m pytest -v
```
Run all tests and check coverage (must be 100%)
```sh
python -m pytest -v --cov=app --cov-report=term-missing --cov-fail-under=100
```
Run only the offline tests (no internet needed)
```sh
python -m pytest -v -m "not integration"
```
Run one test at a time
Copy any line below:
#
What it checks
Command
1
Real GitHub call for `octocat` returns gists (needs internet)
`python -m pytest -v tests/test_api.py::test_octocat_returns_public_gists`
2
`/health` returns ok
`python -m pytest -v tests/test_api.py::test_health_endpoint`
3
Response contains only the 5 useful fields
`python -m pytest -v tests/test_api.py::test_gists_are_simplified`
4
An empty first page returns 404. Later empty pages return 200 and an empty list.
`python -m pytest -v tests/test_api.py::test_no_public_gists_returns_404 tests/test_api.py::test_empty_later_page_returns_empty_list`
5
GitHub error message returns 502, no crash
`python -m pytest -v tests/test_api.py::test_github_error_body_does_not_crash`
6
Unknown user returns 404
`python -m pytest -v tests/test_api.py::test_unknown_user_returns_404`
7
GitHub rate limit returns 502
`python -m pytest -v tests/test_api.py::test_github_error_returns_502`
8
Network failure returns 503
`python -m pytest -v tests/test_api.py::test_github_unreachable_returns_503`
9
`page` / `per_page` are sent on to GitHub
`python -m pytest -v tests/test_api.py::test_pagination_params_are_passed_to_github`
10
Correct GitHub URL and headers
`python -m pytest -v tests/test_api.py::test_fetch_calls_correct_github_url_without_token`
11
`GITHUB_TOKEN` is sent when set
`python -m pytest -v tests/test_api.py::test_fetch_sends_token_when_set`
12
Invalid username returns 422
`python -m pytest -v tests/test_api.py::test_invalid_username_returns_422`
13
`per_page` above 100 returns 422
`python -m pytest -v tests/test_api.py::test_invalid_per_page_returns_422`
Tip: `-k` runs every test whose name contains a word, e.g. `python -m pytest -v -k 404`.
________________________________________
Optional: GitHub token
Without a token, GitHub allows about 60 requests per hour. If you start getting `502` errors, set a token to raise the limit to 5000 per hour:
```sh
PowerShell
$env:GITHUB_TOKEN = "your_token"
Git Bash / macOS / Linux
export GITHUB_TOKEN=your_token
Docker
docker run --rm -p 8080:8080 -e GITHUB_TOKEN=your_token gists-api
```
________________________________________
Project files
```
app/main.py the API: routes and the GitHub call
tests/test_api.py automated tests
requirements.txt libraries needed to run the API
requirements-dev.txt libraries for testing (pytest, pytest-cov)
Dockerfile builds the container (port 8080)
```
Design notes
Simple: one module, three runtime libraries, no database or cache.
Small responses: each gist is trimmed to its useful fields instead of returning GitHub's full data.
Testing: 12 tests use a fake GitHub, so they are fast and work offline. 1 test calls the real GitHub API with `octocat`. Coverage is 100%.
Possible extensions: caching responses, and returning GitHub's paging links.