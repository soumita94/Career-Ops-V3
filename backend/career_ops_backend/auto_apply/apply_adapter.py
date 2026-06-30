"""Adapter from backend database models to the existing Browser Use agent."""

import asyncio

from career_ops_backend.auto_apply.database.schema import Job as AutoApplyJob
from career_ops_backend.database.models import Job, Resume, UserProfile


_resume_context_lock = asyncio.Lock()


class BrowserUseApplyAdapter:
    async def apply(self, *, profile: UserProfile, resume: Resume, job: Job) -> dict:
        from career_ops_backend.auto_apply.browser_agent.agent import JobApplicationAgent
        import career_ops_backend.auto_apply.browser_agent.prompt_builder as prompt_builder

        auto_job = self._to_auto_apply_job(job)
        user_profile = self._to_profile_text(profile, resume)
        user_context = self._to_job_context(job)

        async with _resume_context_lock:
            original_get_resume_url = prompt_builder.get_resume_url
            original_get_resume_provider_name = prompt_builder.get_resume_provider_name
            prompt_builder.get_resume_url = lambda: resume.public_url
            prompt_builder.get_resume_provider_name = lambda: "Uploaded Resume"
            try:
                agent = JobApplicationAgent()
                return await agent.apply(auto_job, user_profile, user_context)
            finally:
                prompt_builder.get_resume_url = original_get_resume_url
                prompt_builder.get_resume_provider_name = original_get_resume_provider_name

    def _to_auto_apply_job(self, job: Job) -> AutoApplyJob:
        return AutoApplyJob(
            id=job.id,
            company_name=job.company_name or "",
            title=job.title or "",
            apply_url=job.apply_url,
            location=job.location,
            company_url=job.company_url,
        )

    def _to_profile_text(self, profile: UserProfile, resume: Resume) -> str:
        fields = {
            "Full Name": profile.full_name,
            "Email": profile.email,
            "Phone": profile.phone,
            "Current Title": profile.current_title,
            "Years of Experience": profile.years_of_experience,
            "LinkedIn": profile.linkedin_url,
            "GitHub": profile.github_url,
            "Portfolio": profile.portfolio_url,
            "Location": ", ".join(filter(None, [profile.city, profile.state, profile.country])),
            "Address": profile.address,
            "Postal Code": profile.postal_code,
            "Citizenship": profile.citizenship,
            "Visa Status": profile.visa_status,
            "Sponsorship Required": profile.sponsorship_required,
            "Highest Degree": profile.highest_degree,
            "University": profile.university,
            "Graduation Year": profile.graduation_year,
            "Preferred Job Title": profile.preferred_job_title,
            "Preferred Location": profile.preferred_location,
            "Expected Salary": profile.expected_salary,
            "Notice Period": profile.notice_period,
            "Willing to Relocate": profile.willing_to_relocate,
            "Willing to Travel": profile.willing_to_travel,
            "Resume URL": resume.public_url,
        }
        return "\n".join(f"{key}: {value}" for key, value in fields.items() if value not in (None, ""))

    def _to_job_context(self, job: Job) -> str:
        fields = {
            "Job Title": job.title,
            "Company": job.company_name,
            "Location": job.location,
            "Location Type": job.location_type,
            "Description": job.description,
            "Salary": job.salary,
            "Employment Type": job.employment_type,
            "Experience Level": job.experience_level,
            "ATS": job.ats,
            "Apply URL": job.apply_url,
        }
        return "\n".join(f"{key}: {value}" for key, value in fields.items() if value)

