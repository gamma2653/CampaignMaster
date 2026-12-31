import { createFileRoute, useRouter } from '@tanstack/react-router';
import { usePointByID, useUpdatePoint } from '../../../../../../query';
import { formOptions, useStore } from '@tanstack/react-form';
import { useAppForm } from '../../../../../../features/shared/components/ctx';
import {
  PointGroup,
  defaultValues,
} from '../../../../../../features/shared/components/fieldgroups/PointGroup';
import { PREFIXES } from '../../../../../../schemas';
import type { Point } from '../../../../../../schemas';
import { useUnsavedChanges } from '../../../../../../features/shared/unsavedChanges';

export const Route = createFileRoute(
  '/campaign/plan/$camp_id/point/$point_id/',
)({
  component: PointDetailComponent,
});

function PointDetailComponent() {
  const { point_id } = Route.useParams();
  const pointID = {
    prefix: PREFIXES.POINT,
    numeric: parseInt(point_id),
  };

  const { data: point, isLoading, error } = usePointByID(pointID);

  if (isLoading) return <div className="p-4">Loading point...</div>;
  // Only when there is no point to show: a failed refetch (one follows every
  // save) keeps the loaded point, and must not take the form and its edits away.
  if (error && !point)
    return <div className="p-4 text-red-500">Error loading point</div>;
  if (!point) return <div className="p-4">Point not found</div>;

  // The form starts from the loaded point, so nothing counts as unsaved before
  // it is typed in. Keyed by the point: opening another point on this route
  // starts a new form, never one still holding the last point's values.
  return <PointEditForm key={point_id} point={point} />;
}

function PointEditForm({ point }: { point: Point }) {
  const router = useRouter();
  const updateMutation = useUpdatePoint();

  const pointOpts = formOptions({
    defaultValues: point,
    onSubmit: async ({ value }) => {
      try {
        await updateMutation.mutateAsync({
          obj_id: value.obj_id,
          name: value.name,
          description: value.description,
          objective: value.objective,
        });
      } catch (err) {
        alert(`Failed to update point: ${(err as Error).message}`);
        return;
      }
      markSaved(value);
      alert('Point updated successfully!');
      router.invalidate();
    },
  });

  const form = useAppForm(pointOpts);
  const values = useStore(form.store, (state) => state.values);
  const { markSaved } = useUnsavedChanges(values, point);

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Edit Point</h1>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          e.stopPropagation();
          form.handleSubmit();
        }}
        className="space-y-4"
      >
        <PointGroup form={form} fields={defaultValues} />

        <form.AppForm>
          <div className="flex flex-col p-2 pb-8">
            <form.SubscribeButton
              label="Update Point"
              className="self-center submit-button"
            />
          </div>
        </form.AppForm>
      </form>
    </div>
  );
}
