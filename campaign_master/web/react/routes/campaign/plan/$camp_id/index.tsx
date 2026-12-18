import { createFileRoute, Link } from '@tanstack/react-router';
import { createFieldMap, formOptions, useStore } from '@tanstack/react-form';
import { useCampaignPlanByID, useUpdateCampaignPlan } from '../../../../query';
import { PREFIXES } from '../../../../schemas';
import type { CampaignPlan } from '../../../../schemas';
import { useAppForm } from '../../../../features/shared/components/ctx';
import { CampaignPlanGroup } from '../../../../features/shared/components/fieldgroups/CampaignPlanGroup';
import { useUnsavedChanges } from '../../../../features/shared/unsavedChanges';

// Default values to ensure all arrays are initialized
const defaultCampaignValues: CampaignPlan = {
  obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 0 },
  title: '',
  version: '',
  setting: '',
  summary: '',
  storyline: [],
  storypoints: [],
  characters: [],
  locations: [],
  items: [],
  rules: [],
  objectives: [],
};

export const Route = createFileRoute('/campaign/plan/$camp_id/')({
  component: CampaignPlanEditForm,
});

function CampaignPlanEditForm() {
  const { camp_id } = Route.useParams();
  const numericId = parseInt(camp_id, 10);

  const {
    data: campaign,
    isLoading,
    error,
  } = useCampaignPlanByID({
    prefix: PREFIXES.CAMPAIGN_PLAN,
    numeric: numericId,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-gray-400">Loading campaign...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-red-400">
          Error loading campaign: {error.message}
        </div>
      </div>
    );
  }

  if (!campaign) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-gray-400">Campaign not found</div>
      </div>
    );
  }

  // Merge API data with defaults to ensure all arrays are initialized
  const mergedCampaign: CampaignPlan = {
    ...defaultCampaignValues,
    ...campaign,
    storyline: campaign.storyline ?? [],
    storypoints: campaign.storypoints ?? [],
    characters: campaign.characters ?? [],
    locations: campaign.locations ?? [],
    items: campaign.items ?? [],
    rules: campaign.rules ?? [],
    objectives: campaign.objectives ?? [],
  };

  // Keyed by the plan: opening another plan on this route (back and forward)
  // starts a new form, never one still holding the last plan's values.
  return <CampaignEditFormInner key={camp_id} campaign={mergedCampaign} />;
}

function CampaignEditFormInner({ campaign }: { campaign: CampaignPlan }) {
  const updateMutation = useUpdateCampaignPlan();

  const campaignPlanOpts = formOptions({
    defaultValues: campaign,
    onSubmit: async ({ value }) => {
      updateMutation.mutate(value, {
        onSuccess: () => {
          markSaved(value);
          alert('Campaign saved successfully!');
        },
        onError: (err) => {
          alert(`Failed to save campaign: ${err.message}`);
        },
      });
    },
  });

  const form = useAppForm(campaignPlanOpts);
  const values = useStore(form.store, (state) => state.values);
  const { markSaved } = useUnsavedChanges(values, campaign);

  return (
    <div>
      <div className="flex justify-end p-2">
        <Link
          to="/campaign/plan/$camp_id/completed"
          params={{ camp_id: String(campaign.obj_id.numeric) }}
          className="bg-green-800 hover:bg-green-700 text-white px-3 py-1.5 rounded text-sm"
        >
          Completed story points
        </Link>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          e.stopPropagation();
          form.handleSubmit();
        }}
      >
        <CampaignPlanGroup
          form={form}
          fields={createFieldMap(defaultCampaignValues)}
        />
        <form.AppForm>
          <div className="flex flex-col p-2 pb-8">
            <form.SubscribeButton
              label={updateMutation.isPending ? 'Saving...' : 'Save Campaign'}
              className="self-center submit-button"
            />
          </div>
        </form.AppForm>
      </form>
    </div>
  );
}
