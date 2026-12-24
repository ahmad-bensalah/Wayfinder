import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node';
import { ScmIntegrations } from '@backstage/integration';
import { createGiteaMergeRequestAction } from './giteaMergeRequest';

/** Registers the Wayfinder scaffolder actions. */
export default createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'wayfinder',
  register({ registerInit }) {
    registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const integrations = ScmIntegrations.fromConfig(config);
        scaffolder.addActions(createGiteaMergeRequestAction({ integrations }));
      },
    });
  },
});
