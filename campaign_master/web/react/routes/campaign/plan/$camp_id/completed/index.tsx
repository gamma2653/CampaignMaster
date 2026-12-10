import { createFileRoute, Link } from '@tanstack/react-router';
import { useCampaignExecution, useCampaignPlanByID } from '../../../../../query';
import { PREFIXES } from '../../../../../schemas';
import type { CampaignExecution, CampaignPlan } from '../../../../../schemas';
import { idKey } from '../../../../../entityNames';
import { completedStorypoints } from '../../../../../completedStorypoints';

export const Route = createFileRoute('/campaign/plan/$camp_id/completed/')({
  component: CompletedStorypointsView,
});

function CompletedStorypointsView() {
  const { camp_id } = Route.useParams();
  const numericId = parseInt(camp_id, 10);

  const {
    data: plan,
    isLoading: planLoading,
    error: planError,
  } = useCampaignPlanByID({
    prefix: PREFIXES.CAMPAIGN_PLAN,
    numeric: numericId,
  });
  const {
    data: executions,
    isLoading: executionsLoading,
    error: executionsError,
  } = useCampaignExecution();

  if (planLoading || executionsLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-gray-400">Loading completed story points...</div>
      </div>
    );
  }

  if (planError) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-red-400">
          Error loading campaign: {planError.message}
        </div>
      </div>
    );
  }

  if (executionsError) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-red-400">
          Error loading sessions: {executionsError.message}
        </div>
      </div>
    );
  }

  if (!plan) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-gray-400">Campaign not found</div>
      </div>
    );
  }

  const campaign = plan as CampaignPlan;
  const storypoints = campaign.storypoints ?? [];
  const completed = completedStorypoints(
    campaign,
    (executions ?? []) as CampaignExecution[],
  );

  return (
    <div className="p-8 max-w-5xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold">Completed Story Points</h1>
          <p className="text-gray-400">
            {campaign.title || 'Untitled Campaign'}
          </p>
        </div>
        <Link
          to="/campaign/plan/$camp_id"
          params={{ camp_id }}
          className="bg-gray-700 hover:bg-gray-600 text-white px-3 py-1.5 rounded text-sm"
        >
          Back to plan
        </Link>
      </div>

      {storypoints.length === 0 ? (
        <p className="text-gray-400">This plan has no story points yet.</p>
      ) : (
        <>
          <p className="text-sm text-gray-300">
            {`${completed.length} of ${storypoints.length} story points completed`}
          </p>
          {completed.length === 0 ? (
            <div className="text-gray-400 space-y-1">
              <p>
                No story point in this plan has been marked Completed in a
                session yet.
              </p>
              <p className="text-sm">
                Mark story points in a session&apos;s Entity Tracking, under{' '}
                <Link
                  to="/campaign/execute"
                  className="text-blue-400 hover:text-blue-300"
                >
                  Campaign Execute
                </Link>
                , with the session linked to this plan.
              </p>
            </div>
          ) : (
            <ul className="space-y-4">
              {completed.map((point) => (
                <li
                  key={idKey(point.pointId)}
                  className="border border-gray-600 rounded p-4 space-y-2"
                >
                  <div className="flex justify-between items-baseline gap-3">
                    <h2 className="text-lg font-semibold">
                      {point.name || (
                        <span className="italic text-gray-400">
                          Unnamed story point
                        </span>
                      )}
                    </h2>
                    <span className="font-mono text-sm text-gray-400">
                      {idKey(point.pointId)}
                    </span>
                  </div>
                  <p className="text-sm text-gray-400">
                    {`Completed in ${point.completions.length} session${point.completions.length === 1 ? '' : 's'}`}
                  </p>
                  <ul className="space-y-2">
                    {point.completions.map((completion) => (
                      <li
                        key={idKey(completion.executionId)}
                        className="border-l-2 border-green-700 pl-3"
                      >
                        <div className="flex flex-wrap items-baseline gap-x-3">
                          <Link
                            to="/campaign/execute/$camp_id"
                            params={{
                              camp_id: String(completion.executionId.numeric),
                            }}
                            className="font-medium text-blue-400 hover:text-blue-300"
                          >
                            {completion.title || 'Untitled session'}
                          </Link>
                          <span className="text-sm text-gray-400">
                            {completion.sessionDate || 'No date'}
                          </span>
                          <span className="font-mono text-xs text-gray-500">
                            {idKey(completion.executionId)}
                          </span>
                        </div>
                        {completion.notes ? (
                          <p className="mt-1 whitespace-pre-wrap text-sm text-gray-300">
                            {completion.notes}
                          </p>
                        ) : (
                          <p className="mt-1 text-sm italic text-gray-500">
                            No notes
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
