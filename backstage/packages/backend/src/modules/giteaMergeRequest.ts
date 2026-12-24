/*
 * Scaffolder action `wayfinder:gitea:merge-request`.
 *
 * The official Gitea module only publishes new repositories. The test
 * environment template needs the other half of a GitOps flow: put files on a
 * new branch of an existing repository and open a merge (pull) request, so a
 * platform engineer reviews the change before Argo CD applies it.
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import {
  createTemplateAction,
  parseRepoUrl,
} from '@backstage/plugin-scaffolder-node';
import { ScmIntegrations } from '@backstage/integration';
import { InputError } from '@backstage/errors';

type FetchFn = typeof fetch;

export interface ChangedFile {
  path: string;
  content: string;
}

/** Read every file under `dir`, returning repo paths under `targetPath`. */
export async function collectFiles(
  dir: string,
  targetPath: string,
): Promise<ChangedFile[]> {
  const out: ChangedFile[] = [];
  async function walk(current: string) {
    for (const entry of await fs.readdir(current, { withFileTypes: true })) {
      const full = path.join(current, entry.name);
      if (entry.isDirectory()) {
        await walk(full);
      } else if (entry.isFile()) {
        const rel = path.relative(dir, full).split(path.sep).join('/');
        out.push({
          path: path.posix.join(targetPath, rel),
          content: await fs.readFile(full, 'utf8'),
        });
      }
    }
  }
  await walk(dir);
  return out.sort((a, b) => a.path.localeCompare(b.path));
}

export interface MergeRequestOptions {
  apiBaseUrl: string; // e.g. http://gitea.127.0.0.1.nip.io:3001/api/v1
  username: string;
  password: string;
  owner: string;
  repo: string;
  baseBranch: string;
  branchName: string;
  title: string;
  description: string;
  files: ChangedFile[];
  fetchFn?: FetchFn;
}

/** Create a branch with the files in one commit, then open a pull request. */
export async function openMergeRequest(
  opts: MergeRequestOptions,
): Promise<{ url: string; number: number }> {
  const doFetch = opts.fetchFn ?? fetch;
  const auth = Buffer.from(`${opts.username}:${opts.password}`).toString(
    'base64',
  );
  const headers = {
    Authorization: `Basic ${auth}`,
    'Content-Type': 'application/json',
  };
  const repoApi = `${opts.apiBaseUrl}/repos/${opts.owner}/${opts.repo}`;

  if (opts.files.length === 0) {
    throw new InputError('No files to put in the merge request');
  }

  const commit = await doFetch(`${repoApi}/contents`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      branch: opts.baseBranch,
      new_branch: opts.branchName,
      message: opts.title,
      files: opts.files.map(f => ({
        operation: 'create',
        path: f.path,
        content: Buffer.from(f.content, 'utf8').toString('base64'),
      })),
    }),
  });
  if (!commit.ok) {
    throw new Error(
      `Gitea refused the commit on ${opts.branchName}: ${commit.status} ${await commit.text()}`,
    );
  }

  const pr = await doFetch(`${repoApi}/pulls`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      head: opts.branchName,
      base: opts.baseBranch,
      title: opts.title,
      body: opts.description,
    }),
  });
  if (!pr.ok) {
    throw new Error(
      `Gitea refused the merge request: ${pr.status} ${await pr.text()}`,
    );
  }
  const json = (await pr.json()) as { html_url: string; number: number };
  return { url: json.html_url, number: json.number };
}

export function createGiteaMergeRequestAction(options: {
  integrations: ScmIntegrations;
  fetchFn?: FetchFn;
}) {
  const { integrations, fetchFn } = options;
  return createTemplateAction({
    id: 'wayfinder:gitea:merge-request',
    description:
      'Commits workspace files to a new branch of a Gitea repository and opens a merge request.',
    schema: {
      input: {
        repoUrl: z =>
          z.string({ description: 'Target repository, host?owner=..&repo=..' }),
        branchName: z => z.string({ description: 'New branch to create' }),
        title: z => z.string({ description: 'Merge request title' }),
        description: z =>
          z.string({ description: 'Merge request body' }).optional(),
        sourcePath: z =>
          z.string({ description: 'Workspace folder with the files' }),
        targetPath: z =>
          z.string({ description: 'Folder in the target repository' }),
        baseBranch: z =>
          z.string({ description: 'Branch to merge into' }).optional(),
      },
      output: {
        pullRequestUrl: z => z.string(),
        pullRequestNumber: z => z.number(),
      },
    },
    async handler(ctx) {
      const { host, owner, repo } = parseRepoUrl(ctx.input.repoUrl, integrations);
      const integration = integrations.gitea.byHost(host);
      if (!integration || !owner) {
        throw new InputError(`No Gitea integration for ${host} with an owner`);
      }
      const { username, password, baseUrl } = integration.config;
      if (!username || !password) {
        throw new InputError(`Gitea credentials for ${host} are not set`);
      }
      const src = path.resolve(ctx.workspacePath, ctx.input.sourcePath);
      if (!src.startsWith(path.resolve(ctx.workspacePath))) {
        throw new InputError('sourcePath must stay inside the workspace');
      }
      const files = await collectFiles(src, ctx.input.targetPath);
      ctx.logger.info(
        `Opening a merge request on ${owner}/${repo} with ${files.length} file(s)`,
      );
      const result = await openMergeRequest({
        apiBaseUrl: `${(baseUrl ?? `http://${host}`).replace(/\/$/, '')}/api/v1`,
        username,
        password,
        owner,
        repo,
        baseBranch: ctx.input.baseBranch ?? 'main',
        branchName: ctx.input.branchName,
        title: ctx.input.title,
        description: ctx.input.description ?? '',
        files,
        fetchFn,
      });
      ctx.output('pullRequestUrl', result.url);
      ctx.output('pullRequestNumber', result.number);
    },
  });
}
