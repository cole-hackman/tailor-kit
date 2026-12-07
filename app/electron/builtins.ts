import type { Template } from '../shared/types.js'

/**
 * Built-in, ATS-friendly, single-column resume templates.
 * They rely only on widely available packages (geometry, titlesec, enumitem,
 * hyperref, xcolor) so they compile under tectonic, pdflatex, and xelatex.
 */

const PREAMBLE = String.raw`\documentclass[letterpaper,11pt]{article}

% --- Packages (all standard / ATS-safe, single column, no graphics) ---
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[margin=0.5in]{geometry}
\usepackage{titlesec}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{xcolor}

\pagestyle{empty}
\setlength{\parindent}{0pt}
\definecolor{accent}{HTML}{1a1a1a}

% Section styling: bold small-caps with a rule under it.
\titleformat{\section}{\large\bfseries\scshape\color{accent}}{}{0em}{}[\vspace{-2pt}\hrule\vspace{2pt}]
\titlespacing{\section}{0pt}{8pt}{4pt}

% Compact bullet lists.
\setlist[itemize]{leftmargin=1.2em, topsep=1pt, itemsep=1pt, parsep=0pt}

% --- Helper macros -------------------------------------------------------
% \role{Title}{Dates}{Company/Org}{Location}
\newcommand{\role}[4]{%
  \vspace{2pt}%
  \noindent\textbf{#1} \hfill \textbf{#2}\\%
  \textit{#3} \hfill \textit{#4}\\[1pt]%
}
% \project{Name}{Tech}{Dates}
\newcommand{\project}[3]{%
  \vspace{2pt}%
  \noindent\textbf{#1} \; \small\textit{#2} \hfill #3\\[1pt]%
}
`

function header(
  name: string,
  tagline: string
): string {
  return String.raw`\begin{document}

% =================== HEADER ===================
\begin{center}
  {\Huge\bfseries ${name}}\\[4pt]
  \small
  ${tagline}
\end{center}
`
}

const SWE_BODY = String.raw`
% =================== SUMMARY ===================
\section{Summary}
Software engineer with experience building reliable, scalable backend and
full-stack systems. Comfortable across the stack: API design, distributed
systems, data modeling, and cloud infrastructure. Bias toward shipping and
measurable impact.

% =================== SKILLS ===================
\section{Technical Skills}
\textbf{Languages:} Python, TypeScript, Go, Java, SQL \\
\textbf{Frameworks:} React, Node.js, FastAPI, Spring Boot \\
\textbf{Infrastructure:} AWS, Docker, Kubernetes, Terraform, PostgreSQL, Redis, Kafka \\
\textbf{Practices:} CI/CD, microservices, distributed systems, testing, observability

% =================== EXPERIENCE ===================
\section{Experience}
\role{Software Engineer}{Jan 2023 -- Present}{Example Corp}{San Francisco, CA}
\begin{itemize}
  \item Designed and shipped a service handling 20M requests/day, cutting p99 latency by 40\% through caching and query optimization.
  \item Led migration of a monolith to microservices, reducing deploy time from 45 min to 6 min and enabling independent team releases.
  \item Mentored 3 junior engineers and drove adoption of automated testing, raising coverage from 55\% to 85\%.
\end{itemize}

\role{Software Engineering Intern}{May 2022 -- Aug 2022}{Startup Inc}{Remote}
\begin{itemize}
  \item Built a real-time analytics dashboard (React, WebSockets) used by 1,000+ internal users.
  \item Automated an ETL pipeline in Python, saving the data team ~10 hours per week.
\end{itemize}

% =================== PROJECTS ===================
\section{Projects}
\project{Distributed Cache}{Go, gRPC, Raft}{2023}
\begin{itemize}
  \item Implemented a consistent-hashing distributed cache with Raft-based replication and automatic failover.
\end{itemize}

% =================== EDUCATION ===================
\section{Education}
\role{B.S. in Computer Science}{2019 -- 2023}{University of Example}{City, ST}
\begin{itemize}
  \item GPA: 3.8/4.0. Relevant coursework: Distributed Systems, Databases, Algorithms, Operating Systems.
\end{itemize}

\end{document}
`

const PM_BODY = String.raw`
% =================== SUMMARY ===================
\section{Summary}
Product manager who ships customer-loved products by pairing user research with
data. Experienced leading cross-functional teams from discovery through launch,
defining roadmaps, and driving measurable business outcomes.

% =================== SKILLS ===================
\section{Skills}
\textbf{Product:} Roadmapping, discovery, prioritization, A/B testing, user research, go-to-market \\
\textbf{Analytics:} SQL, Amplitude, Mixpanel, Google Analytics, Excel \\
\textbf{Tools:} Figma, Jira, Notion, Looker \\
\textbf{Strategy:} OKRs, KPIs, stakeholder management, pricing, competitive analysis

% =================== EXPERIENCE ===================
\section{Experience}
\role{Product Manager}{Jan 2023 -- Present}{Example Corp}{San Francisco, CA}
\begin{itemize}
  \item Owned the activation funnel; ran 20+ A/B tests that lifted new-user activation by 28\%.
  \item Defined and shipped a self-serve onboarding flow, driving \$2.4M in incremental ARR.
  \item Led a squad of 8 (eng, design, data) through quarterly OKR planning and delivery.
\end{itemize}

\role{Associate Product Manager}{Jul 2021 -- Dec 2022}{Startup Inc}{Remote}
\begin{itemize}
  \item Launched a mobile referral program that grew organic signups by 35\%.
  \item Synthesized 50+ user interviews into a prioritized roadmap adopted by leadership.
\end{itemize}

% =================== EDUCATION ===================
\section{Education}
\role{B.S. in Business \& Computer Science}{2017 -- 2021}{University of Example}{City, ST}
\begin{itemize}
  \item GPA: 3.7/4.0. Activities: Product Club President, Case Competition Winner.
\end{itemize}

\end{document}
`

const DATA_BODY = String.raw`
% =================== SUMMARY ===================
\section{Summary}
Data scientist / ML engineer who turns messy data into production models and
clear decisions. Strong in statistics, experimentation, and deploying models
that move business metrics.

% =================== SKILLS ===================
\section{Technical Skills}
\textbf{Languages:} Python, SQL, R \\
\textbf{ML:} PyTorch, TensorFlow, scikit-learn, XGBoost, NLP, deep learning \\
\textbf{Data:} pandas, NumPy, Spark, Airflow, dbt, Snowflake \\
\textbf{Infra:} AWS, Docker, MLflow, feature stores, A/B testing

% =================== EXPERIENCE ===================
\section{Experience}
\role{Machine Learning Engineer}{Jan 2023 -- Present}{Example Corp}{San Francisco, CA}
\begin{itemize}
  \item Built and deployed a recommendation model that increased click-through rate by 18\%.
  \item Designed an experimentation framework enabling 3x faster model iteration.
  \item Reduced training costs 45\% by moving pipelines to spot instances and caching features.
\end{itemize}

\role{Data Scientist}{Jun 2021 -- Dec 2022}{Startup Inc}{Remote}
\begin{itemize}
  \item Developed a churn model (AUC 0.89) that informed retention campaigns saving \$1.1M/yr.
  \item Partnered with product to design and analyze 30+ A/B tests.
\end{itemize}

% =================== EDUCATION ===================
\section{Education}
\role{M.S. in Data Science}{2019 -- 2021}{University of Example}{City, ST}
\begin{itemize}
  \item Focus: statistical learning, deep learning, causal inference.
\end{itemize}

\end{document}
`

const TAGLINE = String.raw`City, ST $\cdot$ \href{mailto:you@example.com}{you@example.com} $\cdot$ (555) 123-4567 \\
\href{https://linkedin.com/in/yourname}{linkedin.com/in/yourname} $\cdot$
\href{https://github.com/yourname}{github.com/yourname} $\cdot$
\href{https://yoursite.com}{yoursite.com}`

function makeTemplate(
  id: string,
  name: string,
  role: string,
  description: string,
  body: string
): Template {
  return {
    id,
    name,
    role,
    description,
    content: PREAMBLE + '\n' + header('Your Name', TAGLINE) + body,
    builtIn: true,
    createdAt: 0,
    updatedAt: 0
  }
}

export const BUILTIN_TEMPLATES: Template[] = [
  makeTemplate(
    'builtin-swe',
    'Software Engineer',
    'SWE',
    'Clean single-column engineering resume. ATS-safe, one page, quantified bullets.',
    SWE_BODY
  ),
  makeTemplate(
    'builtin-pm',
    'Product Manager',
    'PM',
    'Product-focused resume emphasizing outcomes, metrics, and cross-functional leadership.',
    PM_BODY
  ),
  makeTemplate(
    'builtin-data',
    'Data Scientist / ML',
    'Data',
    'ML/DS resume highlighting models shipped and business impact.',
    DATA_BODY
  )
]
