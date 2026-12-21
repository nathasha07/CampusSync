import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { KeyRound, Save, UserCircle } from "lucide-react";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import { fetchMyProfile, updateMyProfile } from "../services/dashboardService";

export function ProfilePage() {
  const queryClient = useQueryClient();
  const { data: profile, isLoading } = useQuery({
    queryKey: ["my-profile"],
    queryFn: fetchMyProfile,
  });

  const [phone, setPhone] = useState("");
  const [bio, setBio] = useState("");
  const [avatarUrl, setAvatarUrl] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  useEffect(() => {
    if (profile) {
      setPhone(profile.phone || "");
      setBio(profile.bio || "");
      setAvatarUrl(profile.avatar_url || "");
    }
  }, [profile]);

  const saveMutation = useMutation({
    mutationFn: () => updateMyProfile({ phone, bio, avatar_url: avatarUrl }),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Profile updated successfully." });
      queryClient.invalidateQueries({ queryKey: ["my-profile"] });
    },
    onError: (err) =>
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to update profile."),
      }),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    saveMutation.mutate();
  };

  return (
    <AppLayout title="My Profile">
      {isLoading || !profile ? (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
          Loading profile...
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Read-only institutional metadata */}
          <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
            <div className="flex items-center gap-3">
              <UserCircle className="w-10 h-10 text-indigo-600 dark:text-indigo-400" />
              <div>
                <h2 className="font-semibold">{profile.full_name || "Campus User"}</h2>
                <p className="text-xs text-slate-500">
                  {profile.role}
                  {profile.designation ? ` • ${profile.designation}` : ""}
                </p>
              </div>
            </div>

            <dl className="space-y-2.5 text-xs pt-2 border-t border-slate-200 dark:border-slate-800">
              <div>
                <dt className="text-slate-500">Institutional Email</dt>
                <dd className="font-medium mt-0.5">{profile.email}</dd>
              </div>
              {(profile.student_id || profile.faculty_id) && (
                <div>
                  <dt className="text-slate-500">Institutional ID</dt>
                  <dd className="font-mono font-medium mt-0.5">
                    {profile.student_id || profile.faculty_id}
                  </dd>
                </div>
              )}
              {profile.department && (
                <div>
                  <dt className="text-slate-500">Department</dt>
                  <dd className="font-medium mt-0.5">
                    {profile.department.name} ({profile.department.code})
                  </dd>
                </div>
              )}
              {profile.admission_year && (
                <div>
                  <dt className="text-slate-500">Admission Year / Academic Level</dt>
                  <dd className="font-medium mt-0.5">
                    Batch {profile.admission_year}
                    {profile.academic_year ? ` • Year ${profile.academic_year}` : ""}
                    {profile.semester ? ` • Sem ${profile.semester}` : ""}
                  </dd>
                </div>
              )}
            </dl>

            <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
              <Link
                to="/change-password"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                <KeyRound className="w-3.5 h-3.5" />
                Change Password
              </Link>
            </div>
          </section>

          {/* Self-editable personal fields */}
          <section className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
            <h3 className="text-sm font-semibold">Editable Personal Information</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-4">
              Academic records (role, department, institutional ID) are managed by Administration.
            </p>

            {feedback && (
              <div
                className={`mb-4 rounded-lg border px-3 py-2 text-xs ${
                  feedback.type === "success"
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                    : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
                }`}
              >
                {feedback.text}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label
                  htmlFor="phone"
                  className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1"
                >
                  Phone Number
                </label>
                <input
                  id="phone"
                  type="text"
                  maxLength={20}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="avatarUrl"
                  className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1"
                >
                  Avatar Image URL (Optional)
                </label>
                <input
                  id="avatarUrl"
                  type="url"
                  placeholder="https://..."
                  value={avatarUrl}
                  onChange={(e) => setAvatarUrl(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="bio"
                  className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1"
                >
                  Bio / Academic Interests
                </label>
                <textarea
                  id="bio"
                  rows={4}
                  maxLength={1000}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={saveMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                {saveMutation.isPending ? "Saving..." : "Save Profile"}
              </button>
            </form>
          </section>
        </div>
      )}
    </AppLayout>
  );
}
