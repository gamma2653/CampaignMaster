import { createFileRoute, useRouter } from '@tanstack/react-router';
import { formOptions, useStore } from '@tanstack/react-form';
import { useAppForm } from '../../../../../../features/shared/components/ctx';
import {
  PointGroup,
  defaultValues,
} from '../../../../../../features/shared/components/fieldgroups/PointGroup';
import { useUnsavedChanges } from '../../../../../../features/shared/unsavedChanges';
import { useCreatePoint } from '../../../../../../query';
import type { Point } from '../../../../../../schemas';

export const Route = createFileRoute('/campaign/plan/$camp_id/point/new/')({
  component: PointCreateComponent,
});

function PointCreateComponent() {
  const { camp_id } = Route.useParams();
  const router = useRouter();
  const createMutation = useCreatePoint();

  const pointOpts = formOptions({
    defaultValues,
    onSubmit: async ({ value }) => {
      let created: Point;
      try {
        created = await createMutation.mutateAsync({
          name: value.name,
          description: value.description,
          objective: value.objective,
        });
      } catch (err) {
        alert(`Failed to create point: ${(err as Error).message}`);
        return;
      }
      markSaved(value);
      alert('Point created successfully!');
      // The point is created: opening it never asks about unsaved changes.
      router.navigate({
        to: '/campaign/plan/$camp_id/point/$point_id',
        params: {
          camp_id,
          point_id: created.obj_id.numeric.toString(),
        },
        ignoreBlocker: true,
      });
    },
  });

  const form = useAppForm(pointOpts);
  const values = useStore(form.store, (state) => state.values);
  const { markSaved } = useUnsavedChanges(values, defaultValues);

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Create New Point</h1>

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
              label="Create Point"
              className="self-center submit-button"
            />
          </div>
        </form.AppForm>
      </form>
    </div>
  );
}
