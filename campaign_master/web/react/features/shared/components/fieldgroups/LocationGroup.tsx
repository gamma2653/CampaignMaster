import { useCallback, useRef } from 'react';
import { withFieldGroup } from '../ctx';
import { Location, PREFIXES } from '../../../../schemas';
import type { CampaignContext } from '../../../ai/types';
import { CoordinatesEditor } from '../CoordinatesEditor';

export const defaultValues = {
  obj_id: {
    prefix: PREFIXES.LOCATION,
    numeric: 0,
  },
  name: '',
  description: '',
  // A new location has no coordinates until some are typed
  coords: null,
} as Location;

// type Props = {
//     classNames?: {
//         all?: string;
//         obj_id?: string;
//         name?: string;
//         description?: string;
//         coords?: string;
//     }
// }

export const LocationGroup = withFieldGroup({
  defaultValues,
  // props: {} as Props,
  render: ({ group }) => {
    // Access parent form's values for campaign context
    const getCampaignContext = useCallback((): CampaignContext => {
      const values = group.state.values as Record<string, unknown>;
      return {
        title: values.title as string | undefined,
        version: values.version as string | undefined,
        setting: values.setting as string | undefined,
        summary: values.summary as string | undefined,
        storyline: values.storyline as CampaignContext['storyline'],
        storypoints: values.storypoints as CampaignContext['storypoints'],
        characters: values.characters as CampaignContext['characters'],
        locations: values.locations as CampaignContext['locations'],
        items: values.items as CampaignContext['items'],
        rules: values.rules as CampaignContext['rules'],
        objectives: values.objectives as CampaignContext['objectives'],
      };
    }, [group.state.values]);

    const getEntityId = useCallback(
      () => group.state.values.obj_id,
      [group.state.values.obj_id],
    );

    // What the coordinate inputs cannot read, if anything; the save is refused
    // while there is a problem, so a typo is never saved as other coordinates.
    const coordsProblem = useRef<string | null>(null);
    const setCoordsProblem = useCallback((problem: string | null) => {
      coordsProblem.current = problem;
    }, []);

    return (
      <div className="flex flex-col gap-2 relative">
        <div className="absolute top-0 right-0">
          <group.AppField name="obj_id">
            {(field) => <field.IDDisplayField />}
          </group.AppField>
        </div>
        <div className="pt-8">
          <group.AppField name="name">
            {(field) => (
              <field.AITextField
                label="Location Name"
                fieldName="name"
                getEntityId={getEntityId}
                getCampaignContext={getCampaignContext}
              />
            )}
          </group.AppField>
        </div>
        <div>
          <group.AppField name="description">
            {(field) => (
              <field.AITextAreaField
                label="Location Description"
                fieldName="description"
                getEntityId={getEntityId}
                getCampaignContext={getCampaignContext}
              />
            )}
          </group.AppField>
        </div>
        <div>
          <h3>Coordinates</h3>
          <group.AppField
            name="coords"
            validators={{
              onSubmit: () => coordsProblem.current ?? undefined,
            }}
          >
            {(field) => (
              <CoordinatesEditor
                value={field.state.value}
                onChange={(coords) => field.handleChange(coords)}
                onProblemChange={setCoordsProblem}
                refused={field.state.meta.errors.length > 0}
              />
            )}
          </group.AppField>
        </div>
      </div>
    );
  },
});
