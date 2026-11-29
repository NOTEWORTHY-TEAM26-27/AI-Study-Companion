"""Run the login, sign-up, quiz and navbar scripts with Node's built-in VM."""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

STATIC = Path(__file__).parents[1] / "noteworthy_app" / "static"

# A small fake page: elements by id, a fetch the test controls, localStorage and location.
PRELUDE = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const flush = () => new Promise(resolve => setImmediate(resolve));
function makeElement(tag) {
  return {
    tag, children: [], textContent: '', value: '', hidden: false, disabled: false, href: '',
    dataset: {}, listeners: {}, attributes: {},
    style: {setProperty(key, value) { this[key] = value; }},
    replaceChildren(...nodes) { this.children = [...nodes]; },
    append(...nodes) { this.children.push(...nodes); },
    appendChild(node) { this.children.push(node); return node; },
    remove() { this.removed = true; },
    setAttribute(key, value) { this.attributes[key] = value; },
    addEventListener(type, handler) { (this.listeners[type] ||= []).push(handler); },
    click() { if (this.onclick) return this.onclick({preventDefault() {}}); },
    insertAdjacentHTML() {},
    querySelector() { return this; },
    get childElementCount() { return this.children.length; }
  };
}
function makePage({fetch, inputs = [], search = '', storage = new Map()}) {
  const ids = new Set(input.ids);
  const elements = new Map();
  const created = [];
  const bySelector = new Map();
  const get = id => {
    // Like a browser: ids in the markup, then elements the script made and gave an id.
    if (!ids.has(id)) return created.find(node => node.id === id) || null;
    if (!elements.has(id)) elements.set(id, makeElement('div'));
    return elements.get(id);
  };
  const page = {get, replaced: [], alerts: [], storage, listeners: {}, windowListeners: {}};
  page.context = {
    console, setImmediate, URLSearchParams,
    alert: message => page.alerts.push(message),
    addEventListener(type, handler) { (page.windowListeners[type] ||= []).push(handler); },
    fetch,
    location: {search, href: '', replace(path) { page.replaced.push(path); }},
    localStorage: {
      getItem: key => (storage.has(key) ? storage.get(key) : null),
      setItem: (key, value) => storage.set(key, String(value)),
      removeItem: key => storage.delete(key)
    },
    crypto: {getRandomValues: bytes => bytes.fill(0xaa)},
    document: {
      getElementById: get,
      createElement: tag => { const node = makeElement(tag); created.push(node); return node; },
      querySelectorAll: selector => (selector === 'input' ? inputs.map(get) : []),
      querySelector: selector => {
        if (selector.startsWith('input')) return null;
        if (!bySelector.has(selector)) bySelector.set(selector, makeElement('div'));
        return bySelector.get(selector);
      },
      addEventListener(type, handler) { (page.listeners[type] ||= []).push(handler); }
    }
  };
  page.context.window = page.context;
  vm.createContext(page.context);
  vm.runInContext(input.script, page.context);
  return page;
}
const reply = (status, body) => ({ok: status >= 200 && status < 300, status, json: async () => body});
"""


def inline_script(name):
    html = (STATIC / name).read_text(encoding="utf-8")
    return html.split("<script>", 1)[1].split("</script>", 1)[0]


def page_ids(name):
    return re.findall(r'id="([^"]+)"', (STATIC / name).read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "Node is required for the browser logic checks")
class AccountPageTests(unittest.TestCase):
    def run_node(self, script, ids, checks):
        result = subprocess.run(
            [shutil.which("node"), "-e", PRELUDE + checks],
            input=json.dumps({"script": script, "ids": ids}),
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_login_posts_to_the_api_and_shows_errors(self):
        checks = r"""
(async () => {
  const posts = [];
  let mode = 'wrong';
  const page = makePage({inputs: ['email', 'password'], async fetch(path, options) {
    posts.push([path, JSON.parse(options.body)]);
    if (mode === 'off') return reply(404, {error: 'Not found'});
    if (mode === 'wrong') return reply(401, {error: 'Email or password is not correct.'});
    return reply(200, {email: 'student@mavs.uta.edu'});
  }});
  const el = page.get;
  await el('login-confirm').click();
  assert.equal(el('status').textContent, 'Enter your email and password.');
  assert.equal(posts.length, 0);

  el('email').value = '  student@mavs.uta.edu '; el('password').value = 'password1';
  await el('login-confirm').click();
  assert.deepEqual(posts[0], ['/api/login', {email: 'student@mavs.uta.edu', password: 'password1'}]);
  assert.equal(el('status').textContent, 'Email or password is not correct.');
  assert.equal(page.context.location.href, '');

  mode = 'off';
  await el('login-confirm').click();
  assert.equal(el('status').textContent, 'Sign-in is not turned on for this server.');

  // Enter in either field logs in.
  mode = 'ok';
  el('email').listeners.keydown[0]({key: 'Enter'});
  await flush();
  assert.equal(page.context.location.href, './dashboard.html');
})().catch(error => { console.error(error); process.exit(1); });
"""
        self.run_node(inline_script("login.html"), page_ids("login.html"), checks)

    def test_signup_sends_the_class_code(self):
        checks = r"""
(async () => {
  const posts = [];
  let status = 403;
  const fields = ['first-name', 'last-name', 'email', 'password', 'class-code'];
  const page = makePage({inputs: fields, async fetch(path, options) {
    posts.push([path, JSON.parse(options.body)]);
    if (status === 403) return reply(403, {error: 'The class code is not correct.'});
    if (status === 404) return reply(404, {error: 'Not found'});
    return reply(201, {email: 'new@mavs.uta.edu'});
  }});
  const el = page.get;
  el('email').value = 'new@mavs.uta.edu'; el('password').value = 'password1';
  await el('signup-confirm').click();
  assert.equal(el('status').textContent, 'Fill in every field marked with *.');
  assert.equal(posts.length, 0);

  el('first-name').value = 'New'; el('last-name').value = 'Student'; el('class-code').value = ' wrong ';
  await el('signup-confirm').click();
  assert.deepEqual(posts[0], ['/api/signup', {email: 'new@mavs.uta.edu', password: 'password1', class_code: 'wrong'}]);
  assert.equal(el('status').textContent, 'The class code is not correct.');

  status = 404;
  await el('signup-confirm').click();
  assert.equal(el('status').textContent, 'Sign-up is not turned on for this server.');

  status = 201;
  el('class-code').listeners.keydown[0]({key: 'Enter'});
  await flush();
  assert.equal(page.context.location.href, './dashboard.html');
})().catch(error => { console.error(error); process.exit(1); });
"""
        self.run_node(inline_script("signup.html"), page_ids("signup.html"), checks)

    def test_quiz_page_loads_from_the_server_and_handles_login(self):
        checks = r"""
(async () => {
  const one = {quiz_id: 'q1', questions: [
    {type: 'Multiple Choice', question: 'From the server?', choices: {A: 'Yes', B: 'No'}, topic: 'Page 1'}
  ]};
  const two = {quiz_id: 'q2', questions: [
    {type: 'True/False', question: 'First?', choices: {}, topic: 'Page 1'},
    {type: 'True/False', question: 'Second?', choices: {}, topic: 'Page 1'}
  ]};
  const submitted = [];
  const server = {me: 200, quiz: 200, submit: 200, down: false, submitDown: false, submitGate: null};
  const fetch = async (path, options = {}) => {
    if (path === '/api/me') return reply(server.me, {email: 'student@mavs.uta.edu'});
    if (path.startsWith('/api/quiz/q')) {
      if (server.down) throw new TypeError('Failed to fetch');
      const quiz = path.endsWith('q2') ? two : one;
      return reply(server.quiz, server.quiz === 200 ? quiz : {error: 'x'});
    }
    if (path === '/api/quiz/submit') {
      if (server.submitDown) throw new TypeError('Failed to fetch');
      submitted.push(JSON.parse(options.body));
      if (server.submitGate) await server.submitGate;
      if (server.submit === 401) return reply(401, {error: 'Log in to continue.'});
      return reply(200, {correct: 1, total: 1, topic_scores: {'Page 1': {correct: 1, total: 1}},
        results: [{correct: true, expected_answer: 'A', source_id: 'p1-1', page: 1}]});
    }
    return reply(404, {error: 'Not found'});
  };
  // The page's clock, moved by the test.
  const clock = page => { page.context.now = 1000000; vm.runInContext('Date.now = () => now', page.context); };

  // Logged out with accounts on: straight to the login page.
  server.me = 401;
  let page = makePage({fetch, search: '?quizId=q1'});
  await flush();
  assert.deepEqual(page.replaced, ['login.html']);

  // A copy saved in this browser is never used; the server copy is shown.
  server.me = 200;
  const storage = new Map([['q1', JSON.stringify({quiz_id: 'q1', questions: [{question: 'Cached?'}]})]]);
  page = makePage({fetch, search: '?quizId=q1', storage});
  clock(page);
  await page.get('startQuiz').click();
  let container = page.get('quiz');
  assert.equal(container.children[0].children[0].textContent, '1. From the server?');

  // One question: Submit shows at once and Next is hidden.
  let [, previous, next, submit] = container.children;
  assert.equal(next.hidden, true);
  assert.equal(submit.hidden, false);
  assert.equal(previous.hidden, true);

  // Session ended before Submit: keep the answers and Submit, and say what to do.
  server.submit = 401;
  await submit.click();
  assert.deepEqual(page.replaced, []);
  assert.deepEqual(page.alerts, ['Your session ended. Log in again in another tab, then press Submit again.']);
  assert.equal(submit.disabled, false);
  assert.equal(submit.hidden, false);

  // No connection on Submit: a plain message, and Submit can be pressed again.
  server.submitDown = true;
  page.alerts.length = 0;
  await submit.click();
  assert.deepEqual(page.alerts, ['The server is not responding. Try again in a minute.']);
  assert.equal(submit.disabled, false);
  server.submitDown = false;

  // A double click grades once, and the results stay visible with the time taken.
  server.submit = 200;
  page.get('results').hidden = true;  // hidden in the page markup until a quiz is graded
  page.context.now += 65000;
  let release;
  server.submitGate = new Promise(resolve => { release = resolve; });
  const first = submit.click();
  const second = submit.click();
  release(); await first; await second;
  server.submitGate = null;
  assert.equal(submitted.length, 2);  // the 401 attempt and one graded attempt
  assert.equal(submitted[1].quiz_id, 'q1');
  assert.equal(page.get('results').hidden, false);
  assert.equal(page.get('quiz-time').textContent, '01:05');
  assert.equal(container.children[0].hidden, false);
  assert.equal(previous.hidden, true);
  assert.equal(submit.hidden, true);

  // Two questions: Next and Previous stop at the ends.
  page = makePage({fetch, search: '?quizId=q2'});
  await page.get('startQuiz').click();
  container = page.get('quiz');
  [, , previous, next, submit] = container.children;
  const shown = () => container.children.slice(0, 2).map(block => !block.hidden);
  assert.deepEqual(shown(), [true, false]);
  assert.deepEqual([previous.hidden, next.hidden, submit.hidden], [true, false, true]);
  next.click(); next.click();
  assert.deepEqual(shown(), [false, true]);
  assert.deepEqual([previous.hidden, next.hidden, submit.hidden], [false, true, false]);
  previous.click(); previous.click();
  assert.deepEqual(shown(), [true, false]);
  assert.deepEqual([previous.hidden, next.hidden, submit.hidden], [true, false, true]);

  // While grading, Previous and Next do nothing; afterwards only the results show.
  next.click();
  let releaseTwo;
  server.submitGate = new Promise(resolve => { releaseTwo = resolve; });
  const grading = submit.click();
  assert.equal(previous.disabled, true);
  assert.equal(next.disabled, true);
  releaseTwo(); await grading;
  server.submitGate = null;
  assert.deepEqual([previous.hidden, next.hidden, submit.hidden], [true, true, true]);
  assert.deepEqual(shown(), [true, true]);

  // Session ended before Begin: go to login instead of saying the quiz is missing.
  server.quiz = 401;
  page = makePage({fetch, search: '?quizId=q1'});
  await page.get('startQuiz').click();
  assert.deepEqual(page.replaced, ['login.html']);

  // Missing quiz: a message and a way back, not an empty page.
  server.quiz = 404;
  page = makePage({fetch, search: '?quizId=q1'});
  await page.get('startQuiz').click();
  let [message, back] = page.get('quiz').children;
  assert.equal(message.textContent, 'Quiz not found. Generate a new quiz from the Study page.');
  assert.equal(back.href, './study.html');
  assert.deepEqual(page.alerts, []);

  // Server error or no connection: not "not found", but a message to try again.
  for (const setup of [() => { server.quiz = 503; }, () => { server.quiz = 200; server.down = true; }]) {
    setup();
    page = makePage({fetch, search: '?quizId=q1'});
    await page.get('startQuiz').click();
    [message, back] = page.get('quiz').children;
    assert.equal(message.textContent, 'Could not load the quiz. Try again in a minute.');
    assert.equal(back.href, './study.html');
  }
  server.down = false;
})().catch(error => { console.error(error); process.exit(1); });
"""
        self.run_node(inline_script("quiz.html"), page_ids("quiz.html"), checks)

    def test_logged_in_pages_list_the_account_documents_and_restore_the_selection(self):
        checks = r"""
(async () => {
  const documents = [
    {id: 'aaaaaa111', name: 'x.pdf', passages: 1, status: 'ready'},
    {id: 'bbbbbb222', name: 'x.pdf', passages: 4, status: 'ready'}
  ];
  const fetch = async path => {
    if (path === '/api/me') return reply(200, {email: 'student@mavs.uta.edu'});
    if (path === '/api/documents') return reply(200, {documents});
    if (path.startsWith('/api/progress?')) return reply(200, {topic_scores: {}});
    throw new Error('Unexpected request ' + path);
  };
  // This browser saved no document IDs and last chose the second PDF.
  const storage = new Map([['noteworthy-selected-document', 'bbbbbb222']]);
  const page = makePage({fetch, storage});
  await flush(); await flush(); await flush();
  if (PAGE === 'index') {
    assert.equal(page.get('documents').children.length, 2);
    return;
  }
  const rows = page.context.document.querySelector('#listing tbody').children;
  assert.deepEqual(rows.map(row => row.children.map(cell => cell.textContent)), [
    ['x.pdf (ID aaaaaa)', '1 passages'], ['x.pdf (ID bbbbbb)', '4 passages']
  ]);
  assert.equal(page.get('selected').textContent, 'x.pdf (ID bbbbbb)');
  assert.equal(page.get('makeQuiz').disabled, false);
})().catch(error => { console.error(error); process.exit(1); });
"""
        index = inline_script("index.html")
        common = (STATIC / "common.js").read_text(encoding="utf-8")
        logged_in = "window.accountState = fetch('/api/me').then(r => r.json());\n"
        study = logged_in + common + "\n" + inline_script("study.html")
        for name, script, ids in [
            ("index", index, page_ids("index.html")),
            ("study", study, page_ids("study.html")),
        ]:
            with self.subTest(page=name):
                self.run_node(script, ids, checks.replace("PAGE", repr(name)))

    def test_navbar_account_menu_and_sign_out(self):
        checks = r"""
(async () => {
  const server = {me: 200, logout: 500};
  const fetch = async path => {
    if (path === '/api/me') return reply(server.me, {email: 'student@mavs.uta.edu'});
    if (path === 'navbar.html') return {ok: true, status: 200, text: async () => '<nav></nav>'};
    if (path === '/api/logout') return reply(server.logout, {});
    throw new Error('Unexpected request ' + path);
  };
  const open = () => {
    const storage = new Map([['noteworthy-selected-document', 'd1'], ['noteworthy-my-documents', '["d1"]']]);
    const page = makePage({fetch, storage});
    page.listeners.DOMContentLoaded.forEach(handler => handler());
    return page;
  };

  let page = open();
  await flush(); await flush(); await flush();
  assert.equal(page.get('profile-name').textContent, 'student@mavs.uta.edu');

  // A failed sign out keeps the student on the page with the session.
  await page.get('sign-out').onclick({preventDefault() {}});
  assert.deepEqual(page.alerts, ['Could not sign out. Try again.']);
  assert.deepEqual(page.replaced, []);
  assert.equal(page.storage.has('noteworthy-selected-document'), true);

  server.logout = 200;
  await page.get('sign-out').onclick({preventDefault() {}});
  assert.deepEqual(page.replaced, ['login.html']);
  assert.equal(page.storage.has('noteworthy-selected-document'), false);
  assert.equal(page.storage.has('noteworthy-my-documents'), false);

  // Accounts on, logged out: go to login. Accounts off: hide the Account menu.
  server.me = 401;
  page = open();
  await flush(); await flush(); await flush();
  assert.deepEqual(page.replaced, ['login.html']);
  // Back after Sign Out can restore a cached page without running it again.
  server.me = 200;
  page = open();
  await flush(); await flush(); await flush();
  server.me = 401;
  page.windowListeners.pageshow.forEach(handler => handler({persisted: false}));
  await flush();
  assert.deepEqual(page.replaced, []);
  page.windowListeners.pageshow.forEach(handler => handler({persisted: true}));
  await flush(); await flush();
  assert.deepEqual(page.replaced, ['login.html']);

  server.me = 404;
  page = open();
  await flush(); await flush(); await flush();
  assert.equal(page.get('account-menu').hidden, true);
})().catch(error => { console.error(error); process.exit(1); });
"""
        navbar_ids = ["navbar"] + page_ids("navbar.html")
        script = (STATIC / "navbar.js").read_text(encoding="utf-8")
        self.run_node(script, navbar_ids, checks)


if __name__ == "__main__":
    unittest.main()
