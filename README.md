# Secure Streamlit AI Agent Portal

This is a deployable Streamlit portal with:
- Supabase email/password authentication
- Invite/admin-created accounts (no public sign-up page)
- Roles: `admin`, `faculty`, `student`
- Admin-only agent management
- Supabase Postgres storage (not local SQLite)
- Row Level Security (RLS) policies in `supabase_setup.sql`
- Agent search, categories and launch links

## Important security model

The app uses the Supabase **publishable/anon key** in Streamlit Secrets. This key is designed for client use only when RLS is enabled. Never use or expose the Supabase `service_role` / secret key in this app, GitHub, or browser code.

The UI hides administration from non-admin users, but the database RLS policies are the actual security boundary. Keep RLS enabled.

## Part A — Create GitHub account and repository

1. Create an account at https://github.com/signup.
2. Verify your email and sign in.
3. Create a repository named `secure-streamlit-agent-portal`.
4. For the easiest initial setup, choose **Private**. Streamlit Community Cloud can deploy private repositories when GitHub access is authorized.
5. Upload `app.py`, `requirements.txt`, `supabase_setup.sql`, `.gitignore`, and `README.md`.
6. Do not upload `.streamlit/secrets.toml` or real credentials.

## Part B — Create Supabase project

1. Visit https://supabase.com/ and create/sign in to an account.
2. Create a new project. Save the database password securely.
3. In Project Settings / API (or Connect), copy:
   - Project URL
   - Publishable key (or legacy anon public key)
4. Open SQL Editor > New query.
5. Paste all contents of `supabase_setup.sql` and run it.
6. In Authentication settings, keep email/password enabled. Disable public sign-ups if the setting is available for your project. Use administrator-created/invited accounts only.
7. Go to Authentication > Users and invite/create your own account.
8. Copy that user's UUID.
9. In SQL Editor, run the final `UPDATE public.profiles ...` statement from the bottom of `supabase_setup.sql`, replacing the placeholder UUID. This makes your own account the first admin.
10. Add more users through Supabase Authentication. New users get the `student` role by default. Change their role in the `profiles` table to `faculty` or `admin` only when authorized.

If you use an invitation flow, set an appropriate Site URL / redirect URL in Supabase Auth settings. For this starter app, users sign in with email and password after the account is created.

## Part C — Deploy to Streamlit Community Cloud

1. Visit https://share.streamlit.io/ and sign in with GitHub.
2. Authorize access to the repository (including private repository access if you chose Private).
3. Click Create app.
4. Choose repository `secure-streamlit-agent-portal`, branch `main`, and main file path `app.py`.
5. Before/after deploying, open App settings > Secrets.
6. Paste the following TOML, replacing the placeholders with your real Supabase project values:

   ```toml
   SUPABASE_URL = "https://YOUR-PROJECT-REF.supabase.co"
   SUPABASE_ANON_KEY = "YOUR-PUBLISHABLE-OR-ANON-KEY"
   ```

7. Save secrets and deploy/reboot the app.
8. Open the generated `https://....streamlit.app` address.

## Part D — Test permissions

1. Sign in with the admin account. Confirm the Manage Agents page appears.
2. Add a test agent and verify it appears in the directory.
3. Create/invite a second user. Confirm its `profiles.role` is `student`.
4. Sign in as the second user. Confirm Manage Agents is not visible.
5. Try to manage records only through the app; RLS should reject non-admin writes even if someone attempts direct API calls.

## Add a user / change a role

- Create or invite the account under Supabase Authentication > Users.
- The SQL trigger creates a profile with `student` role.
- In Supabase Table Editor > `profiles`, update `role` to `faculty` or `admin` as appropriate and keep `active=true`.
- Set `active=false` to block portal access for that user.

## Notes / limitations

- The current starter uses one common agent directory for all authenticated roles. Role-based agent visibility by department or role can be added as a next iteration.
- Agent links open external websites. The portal does not proxy or execute the agent itself.
- Use HTTPS agent URLs wherever possible.
- For production institutional deployment, consider institutional SSO, audit logging, backups, and a formal review of your university's data/security requirements.
- Streamlit Community Cloud is suitable for a prototype/small portal; review its current resource, privacy, and operational limits before relying on it for critical institutional services.
