import { createFileRoute, Link } from '@tanstack/react-router';
import { createFieldMap, formOptions, useStore } from '@tanstack/react-form';
import { useCampaignPlanByID, useUpdateCampaignPlan } from '../../../../query';
import { PREFIXES } from '../../../../schemas';
import type { CampaignPlan } from '../../../../schemas';
import { useAppForm } from '../../../../features/shared/components/ctx';
import { CampaignPlanGroup } from '../../../../features/shared/components/fieldgroups/CampaignPlanGroup';
import { useUnsavedChanges } from '../../../../features/shared/unsavedChanges';
import {
  PLAN_COLLECTIONS,
  adoptSavedIds,
  formToPlan,
  planFormProblem,
  planToForm,
} from '../../../../features/planning/planForm';
import type { PlanFormValues } from '../../../../features/planning/planForm';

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

  // Only when there is no plan to show: a failed refetch (one follows every
  // save) keeps the loaded plan, and must not take the form and its edits away.
  if (error && !campaign) {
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
  return (
    <CampaignEditFormInner
      key={camp_id}
      campaign={planToForm(mergedCampaign)}
    />
  );
}

function CampaignEditFormInner({ campaign }: { campaign: PlanFormValues }) {
  const updateMutation = useUpdateCampaignPlan();

  const campaignPlanOpts = formOptions({
    defaultValues: campaign,
    // Awaited, so that the form counts as submitting (and its button stays
    // disabled) until the save ends: a second save sent meanwhile would
    // create the plan's new members twice.
    onSubmit: async ({ value, formApi }) => {
      const problem = planFormProblem(value);
      if (problem) {
        alert(`Campaign not saved. ${problem}`);
        return;
      }
      let saved: CampaignPlan;
      try {
        saved = await updateMutation.mutateAsync(formToPlan(value));
      } catch (err) {
        alert(`Failed to save campaign: ${(err as Error).message}`);
        return;
      }
      // New members were given their IDs by this save. Only the IDs are taken
      // over: what was typed while it was in flight stays.
      const held = formApi.state.values;
      const adopted = adoptSavedIds(held, value, saved);
      for (const key of PLAN_COLLECTIONS) {
        if (adopted[key] !== held[key]) {
          formApi.setFieldValue(key, adopted[key]);
        }
      }
      markSaved(adoptSavedIds(value, value, saved));
      alert('Campaign saved successfully!');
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
