// =====================================================
// ANALYSIS PAGE
// HIREFIT
// =====================================================

console.log("====================================");
console.log("ANALYSIS JS LOADED");
console.log("====================================");


// =====================================================
// GET HTML ELEMENTS
// =====================================================

const matchScore =
    document.getElementById("matchScore");

const scoreStatus =
    document.getElementById("scoreStatus");

const scoreProgress =
    document.getElementById("scoreProgress");

const requiredSkillCount =
    document.getElementById("requiredSkillCount");

const matchedSkillCount =
    document.getElementById("matchedSkillCount");

const missingSkillCount =
    document.getElementById("missingSkillCount");

const scoreExplanation =
    document.getElementById("scoreExplanation");

const resumeSkills =
    document.getElementById("resumeSkills");

const jobSkills =
    document.getElementById("jobSkills");

const matchedSkills =
    document.getElementById("matchedSkills");

const missingSkills =
    document.getElementById("missingSkills");

const matchedKeywords =
    document.getElementById("matchedKeywords");

const missingKeywords =
    document.getElementById("missingKeywords");

const recommendations =
    document.getElementById("recommendations");

const resumeWordCount =
    document.getElementById("resumeWordCount");

const jobWordCount =
    document.getElementById("jobWordCount");

const analysisStatus =
    document.getElementById("analysisStatus");

const errorSection =
    document.getElementById("errorSection");

const errorMessage =
    document.getElementById("errorMessage");

const dashboardButton =
    document.getElementById("dashboardButton");


// =====================================================
// CHECK ELEMENTS
// =====================================================

console.log(
    "matchScore:",
    matchScore
);

console.log(
    "scoreStatus:",
    scoreStatus
);

console.log(
    "scoreProgress:",
    scoreProgress
);

console.log(
    "requiredSkillCount:",
    requiredSkillCount
);

console.log(
    "matchedSkillCount:",
    matchedSkillCount
);

console.log(
    "missingSkillCount:",
    missingSkillCount
);

console.log(
    "resumeSkills:",
    resumeSkills
);

console.log(
    "jobSkills:",
    jobSkills
);

console.log(
    "matchedSkills:",
    matchedSkills
);

console.log(
    "missingSkills:",
    missingSkills
);


// =====================================================
// BACK TO DASHBOARD
// =====================================================

if (dashboardButton) {

    dashboardButton.addEventListener(
        "click",
        function (event) {

            event.preventDefault();

            window.location.href =
                "dashboard.html";

        }
    );

}


// =====================================================
// GET SAVED ANALYSIS
// =====================================================

const savedResult =
    sessionStorage.getItem(
        "analysisResult"
    );


console.log(
    "Saved analysis result:",
    savedResult
);


// =====================================================
// CHECK RESULT
// =====================================================

if (!savedResult) {

    showError(
        "No analysis result found. Please analyze your resume again."
    );

}
else {

    try {

        const data =
            JSON.parse(
                savedResult
            );


        console.log(
            "Analysis data:",
            data
        );


        displayAnalysis(
            data
        );

    }
    catch (error) {

        console.error(
            "JSON parsing error:",
            error
        );


        showError(
            "Unable to read the analysis result."
        );

    }

}


// =====================================================
// DISPLAY ANALYSIS
// =====================================================

function displayAnalysis(data) {

    console.log(
        "Displaying analysis..."
    );


    // =================================================
    // STATUS
    // =================================================

    if (analysisStatus) {

        analysisStatus.textContent =
            data.message ||
            "Resume analyzed successfully.";

        analysisStatus.style.color =
            "var(--ok)";

    }


    // =================================================
    // GET SKILL ARRAYS
    // =================================================

    const resumeSkillList =
        Array.isArray(data.resume_skills)
            ? data.resume_skills
            : [];


    const jobSkillList =
        Array.isArray(data.job_skills)
            ? data.job_skills
            : [];


    const matchedSkillList =
        Array.isArray(data.matched_skills)
            ? data.matched_skills
            : [];


    const missingSkillList =
        Array.isArray(data.missing_skills)
            ? data.missing_skills
            : [];


    // =================================================
    // ATS SCORE
    // =================================================

    let score =
        Number(
            data.skill_match_score ??
            data.match_score ??
            0
        );


    // Keep score between 0 and 100

    score =
        Math.min(
            Math.max(score, 0),
            100
        );


    if (matchScore) {

        matchScore.textContent =
            (Math.round(score * 10) / 10) + "%";

    }


    // =================================================
    // SCORE COUNTS
    // =================================================

    if (requiredSkillCount) {

        requiredSkillCount.textContent =
            jobSkillList.length;

    }


    if (matchedSkillCount) {

        matchedSkillCount.textContent =
            matchedSkillList.length;

    }


    if (missingSkillCount) {

        missingSkillCount.textContent =
            missingSkillList.length;

    }


    // =================================================
    // PROGRESS BAR
    // =================================================

    if (scoreProgress) {

        scoreProgress.style.width =
            score + "%";

    }


    // =================================================
    // REMOVE OLD SCORE CLASSES
    // =================================================

    if (matchScore) {

        matchScore.classList.remove(
            "low-score",
            "medium-score",
            "high-score"
        );

    }


    if (scoreProgress) {

        scoreProgress.classList.remove(
            "low-progress",
            "medium-progress",
            "high-progress"
        );

    }


    // =================================================
    // SCORE CLASSIFICATION
    // =================================================

    if (score < 40) {

        // ---------------------------------------------
        // LOW
        // ---------------------------------------------

        if (matchScore) {

            matchScore.classList.add(
                "low-score"
            );

        }


        if (scoreProgress) {

            scoreProgress.classList.add(
                "low-progress"
            );

        }


        if (scoreStatus) {

            scoreStatus.textContent =
                "Low ATS Match";

            scoreStatus.className =
                "score-status low-status";

        }


        if (scoreExplanation) {

            scoreExplanation.textContent =
                "Your resume has a low match with the skills required by this job. Consider adding relevant skills and experience if you genuinely have them.";

        }

    }
    else if (score < 70) {

        // ---------------------------------------------
        // MODERATE
        // ---------------------------------------------

        if (matchScore) {

            matchScore.classList.add(
                "medium-score"
            );

        }


        if (scoreProgress) {

            scoreProgress.classList.add(
                "medium-progress"
            );

        }


        if (scoreStatus) {

            scoreStatus.textContent =
                "Moderate ATS Match";

            scoreStatus.className =
                "score-status medium-status";

        }


        if (scoreExplanation) {

            scoreExplanation.textContent =
                "Your resume has a moderate match with the job requirements. Consider strengthening the relevant skills and experience shown in your resume.";

        }

    }
    else {

        // ---------------------------------------------
        // STRONG
        // ---------------------------------------------

        if (matchScore) {

            matchScore.classList.add(
                "high-score"
            );

        }


        if (scoreProgress) {

            scoreProgress.classList.add(
                "high-progress"
            );

        }


        if (scoreStatus) {

            scoreStatus.textContent =
                "Strong ATS Match";

            scoreStatus.className =
                "score-status high-status";

        }


        if (scoreExplanation) {

            scoreExplanation.textContent =
                "Your resume has a strong match with the skills required by this job.";

        }

    }


    // =================================================
    // RESUME SKILLS
    // =================================================

    displaySkills(
        resumeSkills,
        resumeSkillList,
        "resume"
    );


    // =================================================
    // JOB REQUIRED SKILLS
    // =================================================

    displaySkills(
        jobSkills,
        jobSkillList,
        "job"
    );


    // =================================================
    // MATCHED SKILLS
    // =================================================

    displaySkills(
        matchedSkills,
        matchedSkillList,
        "matched"
    );


    // =================================================
    // MISSING SKILLS
    // =================================================

    displaySkills(
        missingSkills,
        missingSkillList,
        "missing"
    );


    // =================================================
    // MATCHED KEYWORDS
    // =================================================

    const matchedKeywordList =
        Array.isArray(data.matched_keywords)
            ? data.matched_keywords
            : [];


    displayKeywords(
        matchedKeywords,
        matchedKeywordList,
        "matched"
    );


    // =================================================
    // MISSING KEYWORDS
    // =================================================

    const missingKeywordList =
        Array.isArray(data.missing_keywords)
            ? data.missing_keywords
            : [];


    displayKeywords(
        missingKeywords,
        missingKeywordList,
        "missing"
    );


    // =================================================
    // RECOMMENDATIONS
    // =================================================

    displayRecommendations(
        data.recommendations || []
    );


    // =================================================
    // WORD COUNTS
    // =================================================

    if (resumeWordCount) {

        resumeWordCount.textContent =
            data.resume_word_count || 0;

    }


    if (jobWordCount) {

        jobWordCount.textContent =
            data.job_description_word_count || 0;

    }


    console.log(
        "===================================="
    );

    console.log(
        "ANALYSIS DISPLAYED SUCCESSFULLY"
    );

    console.log(
        "Score:",
        score
    );

    console.log(
        "Required skills:",
        jobSkillList.length
    );

    console.log(
        "Matched skills:",
        matchedSkillList.length
    );

    console.log(
        "Missing skills:",
        missingSkillList.length
    );

    console.log(
        "===================================="
    );

}


// =====================================================
// DISPLAY SKILLS
// =====================================================

function displaySkills(
    container,
    skills,
    type
) {

    if (!container) {

        return;

    }


    container.innerHTML =
        "";


    // Make sure it is an array

    if (!Array.isArray(skills)) {

        skills = [];

    }


    // =================================================
    // EMPTY
    // =================================================

    if (skills.length === 0) {

        const message =
            document.createElement("p");


        if (type === "missing") {

            message.textContent =
                "No missing skills found.";

        }
        else if (type === "matched") {

            message.textContent =
                "No matched skills found.";

        }
        else if (type === "resume") {

            message.textContent =
                "No skills detected in resume.";

        }
        else {

            message.textContent =
                "No skills detected in job description.";

        }


        message.className =
            "empty-skill";


        container.appendChild(
            message
        );


        return;

    }


    // =================================================
    // CREATE SKILL TAGS
    // =================================================

    skills.forEach(
        function (skill) {

            const span =
                document.createElement("span");


            span.className =
                "keyword";


            // -----------------------------------------
            // TYPE CLASS
            // -----------------------------------------

            if (type === "matched") {

                span.classList.add(
                    "matched"
                );

            }
            else if (type === "missing") {

                span.classList.add(
                    "missing"
                );

            }
            else if (type === "resume") {

                span.classList.add(
                    "resume-skill"
                );

            }
            else if (type === "job") {

                span.classList.add(
                    "job-skill"
                );

            }


            // -----------------------------------------
            // SKILL TEXT
            // -----------------------------------------

            span.textContent =
                skill;


            container.appendChild(
                span
            );

        }
    );

}


// =====================================================
// DISPLAY KEYWORDS
// =====================================================

function displayKeywords(
    container,
    keywords,
    type
) {

    if (!container) {

        return;

    }


    container.innerHTML =
        "";


    if (!Array.isArray(keywords)) {

        keywords = [];

    }


    // =================================================
    // EMPTY
    // =================================================

    if (keywords.length === 0) {

        const message =
            document.createElement("p");


        message.textContent =
            type === "missing"
                ? "No missing keywords found."
                : "No matched keywords found.";


        message.className =
            "empty-keyword";


        container.appendChild(
            message
        );


        return;

    }


    // =================================================
    // CREATE KEYWORD TAGS
    // =================================================

    keywords.forEach(
        function (keyword) {

            const span =
                document.createElement("span");


            span.className =
                "keyword";


            if (type === "matched") {

                span.classList.add(
                    "matched"
                );

            }
            else {

                span.classList.add(
                    "missing"
                );

            }


            span.textContent =
                keyword;


            container.appendChild(
                span
            );

        }
    );

}


// =====================================================
// DISPLAY RECOMMENDATIONS
// =====================================================

function displayRecommendations(
    items
) {

    if (!recommendations) {

        return;

    }


    recommendations.innerHTML =
        "";


    if (!Array.isArray(items)) {

        items = [];

    }


    // =================================================
    // EMPTY
    // =================================================

    if (items.length === 0) {

        const li =
            document.createElement("li");


        li.textContent =
            "No recommendations available.";


        recommendations.appendChild(
            li
        );


        return;

    }


    // =================================================
    // CREATE RECOMMENDATIONS
    // =================================================

    items.forEach(
        function (item) {

            const li =
                document.createElement("li");


            li.textContent =
                item;


            recommendations.appendChild(
                li
            );

        }
    );

}


// =====================================================
// SHOW ERROR
// =====================================================

function showError(
    message
) {

    console.error(
        "Analysis error:",
        message
    );


    // =================================================
    // ERROR SECTION
    // =================================================

    if (errorSection) {

        errorSection.style.display =
            "block";

    }


    // =================================================
    // ERROR MESSAGE
    // =================================================

    if (errorMessage) {

        errorMessage.textContent =
            message;

    }


    // =================================================
    // STATUS
    // =================================================

    if (analysisStatus) {

        analysisStatus.textContent =
            "Analysis could not be loaded.";

        analysisStatus.style.color =
            "var(--bad)";

    }


    // =================================================
    // RESET SCORE
    // =================================================

    if (matchScore) {

        matchScore.textContent =
            "0%";

    }


    if (scoreStatus) {

        scoreStatus.textContent =
            "Analysis unavailable";

    }


    if (scoreProgress) {

        scoreProgress.style.width =
            "0%";

    }

}