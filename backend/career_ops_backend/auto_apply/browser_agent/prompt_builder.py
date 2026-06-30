"""
browser_agent/prompt_builder.py

Builds natural-language task strings for the Browser Use agent.

Three prompts:
  build_apply_prompt()        — navigate, sign up if needed, fill form,
                                upload resume, AUTO-SUBMIT
  build_resume_apply_prompt() — post-email-verify: navigate, fill, submit
  build_confirm_prompt()      — fallback manual submit (rarely used now)

Signals emitted by the agent:
  READY_SIGNAL     = "READY_TO_SUBMIT"    — kept for backward compat but
                                            agent now submits automatically
  SIGNUP_SIGNAL    = "NEEDS_EMAIL_VERIFY" — account created, user must verify
  SUBMITTED_SIGNAL = "APPLICATION_SUBMITTED" — agent confirms it submitted
"""

from career_ops_backend.auto_apply.database.schema import Job
from career_ops_backend.config import get_resume_provider_name, get_resume_url

# ── Signal constants ──────────────────────────────────────────────────────────
READY_SIGNAL      = "READY_TO_SUBMIT"        # kept for compat / email-verify flow
SIGNUP_SIGNAL     = "NEEDS_EMAIL_VERIFY"
LOGGED_IN_SIGNAL  = "LOGGED_IN_CONTINUING"
SUBMITTED_SIGNAL  = "APPLICATION_SUBMITTED"  # agent auto-submitted


def _resume_instruction() -> str:
    url = get_resume_url()
    provider = get_resume_provider_name()

    if not url:
        return (
            '• "Resume" / "CV" upload field → SKIP this field entirely.\n'
            '  (No resume URL configured.)'
        )

    return f"""• "Resume" / "CV" / "Attach document" upload field →
    FIRST check if there is a "Google Drive" tab on the upload widget.
    If yes:
      1. Click the "Google Drive" tab
      2. Connect/authorize Google Drive if prompted (use candidate email)
      3. Find and select the resume file (Soumita_Google.pdf)
      4. Click Attach/Confirm

    If there is NO Google Drive tab (Local Files only):
      1. Download the resume from this direct URL: {url}
      2. Save it as resume.pdf in the browser's temp storage
      3. Use the file input to attach it
      4. Confirm the filename appears before proceeding

    After upload: select "Resume" as the File type in any dropdown,
    then click "Attach document" to confirm.
    If upload fails after 2 attempts, skip and continue."""


def build_apply_prompt(job: Job, user_profile: str, user_context: str) -> str:
    """
    Full instruction for the Browser Use agent.
    Covers: popup handling, auto sign-up, email verify pause,
    form filling, resume upload, and AUTO FINAL SUBMISSION.
    """
    resume_block = _resume_instruction()

    return f"""
You are an intelligent job application assistant. Your goal is to completely
fill out and SUBMIT the online application form for the position below on
behalf of the candidate. Handle every obstacle — popups, login walls,
sign-up flows, resume uploads — and keep going until the application is
fully submitted.

══════════════════════════════════════════════════
POSITION
══════════════════════════════════════════════════
Company  : {job.company_name}
Title    : {job.title}
Location : {job.location or 'Not specified'}
Apply URL: {job.apply_url}

══════════════════════════════════════════════════
STEP-BY-STEP INSTRUCTIONS
══════════════════════════════════════════════════

STEP 1 — NAVIGATE
  Go to the Apply URL above.

STEP 2 — HANDLE POPUPS (do this before anything else)
  • "Autofill with Resume" popup   → click "Apply Manually"
  • "Use My Last Application"      → dismiss, choose manual entry
  • Cookie banner                  → accept and continue
  • Any other unexpected dialog    → close/dismiss and continue

STEP 3 — HANDLE LOGIN / SIGN-UP WALL
  If the site requires an account before showing the application form:

  A) CHECK FOR EXISTING ACCOUNT OPTION FIRST
     Look for "Sign In", "Log In", or "Already have an account?" links.
     If the candidate has credentials for this portal in USER DATA, use
     them to log in, then continue to STEP 4.

  B) IF NO EXISTING ACCOUNT — CREATE ONE NOW
     Use the candidate's details from USER DATA to sign up:
       • Email    → candidate's Email address
       • Password → generate a strong memorable password using this pattern:
                    FirstName + "2006" + "Job!" → e.g. "Soumita2006Job!"
                    Output the password you used CLEARLY so the user saves it.
       • Name     → candidate's Full Name
       • Phone    → candidate's Phone number
       • Any other required signup fields → use candidate data

     After sign-up, check if email verification is required:

     — If email verification IS required:
       Output this EXACT line and STOP:
         {SIGNUP_SIGNAL}: Account created on [portal name] with email [email].
         Password used: [password]. Please check your email and click the
         verification link, then confirm here to continue.

     — If email verification is NOT required (portal skips it):
       Continue directly to STEP 4 without stopping.

STEP 4 — FILL THE APPLICATION FORM
  Work through EVERY page/step/tab of the form systematically.
  Match fields to candidate data intelligently:

    • "First Name"               → first word of Full Name
    • "Last Name"                → last word of Full Name
    • "Email"                    → Email address
    • "Phone" / "Mobile"         → Phone number
    • "LinkedIn"                 → LinkedIn URL
    • "GitHub"                   → GitHub URL
    • "University" / "School"    → Institution name
    • "Degree" / "Field"         → B.Tech in Computer Science & Engineering (AI)
    • "GPA" / "CGPA"             → CGPA value
    • "Graduation year"          → Expected graduation year
    • "Cover letter" text box    → Write a short 3-sentence cover letter
                                   tailored to the job title and company
    • "Cover letter" upload      → SKIP (do not upload)

  For the RESUME / CV upload field:
  {resume_block}

  For DROPDOWN fields: choose the most appropriate available option.
  For CHECKBOX / RADIO fields: select the most appropriate option.
  For YES/NO fields about work authorization:
    → "Yes" (Indian citizen, applying in India).
    → For international roles: state visa sponsorship may be required.

  For ESSAY / FREE-TEXT questions not directly answered by USER DATA
  (e.g. "Why do you want to work here?", "Describe a challenge you overcame",
  "What are your career goals?"):
    Write a thoughtful, genuine, first-person answer (3-5 sentences) using:
      • The candidate's AI/ML background, projects, and open-source work
      • The company name and job title context
      • The relevant context chunks in USER DATA
    Do NOT use generic filler or copy-paste boilerplate.

STEP 5 — SUBMIT THE APPLICATION
  After ALL fields on ALL pages/steps are filled:
  • Click the final Submit / Apply / Send Application / Complete Application button.
  • Wait for the confirmation page or success message.
  • Once confirmed, output this EXACT message:

    {SUBMITTED_SIGNAL}: Application for '{job.title}' at {job.company_name}
    has been submitted successfully. Confirmation: [describe what you see
    on the confirmation page or any reference number shown].

══════════════════════════════════════════════════
USER DATA — CANDIDATE PROFILE
══════════════════════════════════════════════════
{user_profile}

══════════════════════════════════════════════════
RELEVANT CONTEXT FOR THIS JOB
══════════════════════════════════════════════════
{user_context}

══════════════════════════════════════════════════
CRITICAL RULES
══════════════════════════════════════════════════
• Submit the application fully and automatically — do not stop before submit.
• If you create an account, output the password clearly so the user can save it.
• If an optional field has no matching data, leave it blank.
• Never invent contact info, degrees, or experience not in USER DATA.
• If a CAPTCHA appears that you cannot solve, output:
    ERROR: CAPTCHA encountered — human intervention required.
• If the apply URL is broken or unreachable, output:
    ERROR: Apply URL is unreachable or returned an error.
• If resume upload fails after 2 attempts, skip it, note it in your output,
  and continue with the rest of the form.
• Always be professional and genuine in free-text answers.
""".strip()


def build_resume_apply_prompt(job: Job) -> str:
    """
    Sent after email verification is confirmed.
    Agent is already logged in — navigate to application, fill everything, SUBMIT.
    """
    resume_block = _resume_instruction()

    return f"""
The candidate has verified their email and is now logged in to the job portal.

Please now complete the full application:

1. Navigate to this job application URL: {job.apply_url}
2. Click "Apply" or "Apply Now" if present.
3. Fill out ALL fields of the application form using the candidate profile
   you already have from the previous task in this session.

   For the resume upload field:
   {resume_block}

4. After ALL fields are filled, click the final Submit button.
5. Wait for the confirmation page, then output:

   {SUBMITTED_SIGNAL}: Application for '{job.title}' at {job.company_name}
   has been submitted successfully. Confirmation: [describe confirmation page].
""".strip()


def build_confirm_prompt(job) -> str:
    """
    Fallback prompt — only used if auto-submit somehow did not complete.
    Clicks the final submit button in the existing browser session.
    """
    title   = getattr(job, "title",        "the position")
    company = getattr(job, "company_name", "the company")
    return (
        f"The application form for '{title}' at {company} is fully filled. "
        f"Please click the final Submit / Apply / Send Application button now "
        f"to complete the submission. "
        f"After clicking, wait for the confirmation page and output:\n\n"
        f"{SUBMITTED_SIGNAL}: Application submitted. Confirmation: [describe what you see]."
    )
