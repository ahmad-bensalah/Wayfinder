import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { ConfigReader } from '@backstage/config';
import { ScmIntegrations } from '@backstage/integration';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import {
  collectFiles,
  createGiteaMergeRequestAction,
  openMergeRequest,
} from './giteaMergeRequest';

function fakeFetch(responses: Array<{ status: number; body: unknown }>) {
  const calls: Array<{ url: string; init: RequestInit }> = [];
  const fn = jest.fn(async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    const r = responses.shift()!;
    return {
      ok: r.status < 300,
      status: r.status,
      json: async () => r.body,
      text: async () => JSON.stringify(r.body),
    } as Response;
  });
  return { fn: fn as unknown as typeof fetch, calls };
}

describe('collectFiles', () => {
  it('maps workspace files to target paths, sorted', async () => {
    const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'wf-'));
    await fs.mkdir(path.join(dir, 'sub'));
    await fs.writeFile(path.join(dir, 'b.yaml'), 'b: 1\n');
    await fs.writeFile(path.join(dir, 'sub', 'a.yaml'), 'a: 1\n');
    const files = await collectFiles(dir, 'environments/demo');
    expect(files).toEqual([
      { path: 'environments/demo/b.yaml', content: 'b: 1\n' },
      { path: 'environments/demo/sub/a.yaml', content: 'a: 1\n' },
    ]);
  });
});

describe('openMergeRequest', () => {
  const base = {
    apiBaseUrl: 'http://gitea.test/api/v1',
    username: 'bot',
    password: 'secret',
    owner: 'platform',
    repo: 'gitops',
    baseBranch: 'main',
    branchName: 'env/demo',
    title: 'Add demo env',
    description: 'body',
    files: [{ path: 'environments/demo.yaml', content: 'name: demo\n' }],
  };

  it('commits on a new branch, then opens the pull request', async () => {
    const { fn, calls } = fakeFetch([
      { status: 201, body: {} },
      { status: 201, body: { html_url: 'http://gitea.test/pr/7', number: 7 } },
    ]);
    const res = await openMergeRequest({ ...base, fetchFn: fn });
    expect(res).toEqual({ url: 'http://gitea.test/pr/7', number: 7 });

    expect(calls[0].url).toBe('http://gitea.test/api/v1/repos/platform/gitops/contents');
    const commit = JSON.parse(calls[0].init.body as string);
    expect(commit.new_branch).toBe('env/demo');
    expect(commit.branch).toBe('main');
    expect(Buffer.from(commit.files[0].content, 'base64').toString()).toBe('name: demo\n');
    expect((calls[0].init.headers as Record<string, string>).Authorization).toBe(
      `Basic ${Buffer.from('bot:secret').toString('base64')}`,
    );

    expect(calls[1].url).toBe('http://gitea.test/api/v1/repos/platform/gitops/pulls');
    expect(JSON.parse(calls[1].init.body as string)).toMatchObject({
      head: 'env/demo',
      base: 'main',
    });
  });

  it('stops and reports when Gitea refuses the commit', async () => {
    const { fn, calls } = fakeFetch([{ status: 422, body: { message: 'branch exists' } }]);
    await expect(openMergeRequest({ ...base, fetchFn: fn })).rejects.toThrow(/422/);
    expect(calls).toHaveLength(1);
  });

  it('refuses an empty change', async () => {
    const { fn } = fakeFetch([]);
    await expect(openMergeRequest({ ...base, files: [], fetchFn: fn })).rejects.toThrow(
      /No files/,
    );
  });
});

describe('wayfinder:gitea:merge-request action', () => {
  const integrations = ScmIntegrations.fromConfig(
    new ConfigReader({
      integrations: {
        gitea: [
          {
            host: 'gitea.test',
            baseUrl: 'http://gitea.test',
            username: 'bot',
            password: 'secret',
          },
        ],
      },
    }),
  );

  it('reads the workspace folder and outputs the merge request', async () => {
    const workspacePath = await fs.mkdtemp(path.join(os.tmpdir(), 'wf-ws-'));
    await fs.mkdir(path.join(workspacePath, 'env'));
    await fs.writeFile(path.join(workspacePath, 'env', 'demo.yaml'), 'name: demo\n');
    const { fn, calls } = fakeFetch([
      { status: 201, body: {} },
      { status: 201, body: { html_url: 'http://gitea.test/pr/3', number: 3 } },
    ]);
    const action = createGiteaMergeRequestAction({ integrations, fetchFn: fn });
    const ctx = createMockActionContext({
      workspacePath,
      input: {
        repoUrl: 'gitea.test?owner=platform&repo=gitops',
        branchName: 'env/demo',
        title: 'Add demo',
        sourcePath: 'env',
        targetPath: 'environments',
      },
    });
    await action.handler(ctx);
    const commit = JSON.parse(calls[0].init.body as string);
    expect(commit.files.map((f: { path: string }) => f.path)).toEqual([
      'environments/demo.yaml',
    ]);
    expect(ctx.output).toHaveBeenCalledWith('pullRequestUrl', 'http://gitea.test/pr/3');
    expect(ctx.output).toHaveBeenCalledWith('pullRequestNumber', 3);
  });

  it('rejects a sourcePath that leaves the workspace', async () => {
    const workspacePath = await fs.mkdtemp(path.join(os.tmpdir(), 'wf-ws-'));
    const action = createGiteaMergeRequestAction({ integrations });
    const ctx = createMockActionContext({
      workspacePath,
      input: {
        repoUrl: 'gitea.test?owner=platform&repo=gitops',
        branchName: 'x',
        title: 'x',
        sourcePath: '../../etc',
        targetPath: 'environments',
      },
    });
    await expect(action.handler(ctx)).rejects.toThrow(/inside the workspace/);
  });
});
