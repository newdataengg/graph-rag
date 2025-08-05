# 🔍 Graph RAG: Advanced Dependency Analysis & Vulnerability Remediation

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.15.0-green.svg)](https://neo4j.com/)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4-orange.svg)](https://openai.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A comprehensive **Graph-based Retrieval-Augmented Generation (RAG)** system that combines intelligent dependency scanning, vulnerability analysis, and AI-powered remediation recommendations. This system leverages Neo4j graph databases and advanced AI agents to provide deep insights into software dependencies and security vulnerabilities.

## 🚀 Features

### 📊 Dependency Graph Analysis
- **Multi-language Support**: Python, JavaScript, TypeScript, Java, Go, Rust, PHP, Ruby
- **Intelligent Parsing**: Detects direct imports, relative imports, and external package dependencies
- **Real-time Monitoring**: Tracks repository changes and updates dependency graphs
- **Graph Visualization**: Neo4j-powered dependency visualization and querying

### 🛡️ Vulnerability Analysis & Remediation
- **Multi-source Scanning**: Integrates with CVE, GitHub Security Advisories, and Snyk databases
- **AI-Powered Analysis**: Intelligent graph traversal agents for impact assessment
- **Smart Remediation**: Context-aware recommendations with risk analysis
- **Comprehensive Reporting**: Detailed vulnerability reports with remediation steps

### 🤖 Agentic AI Architecture
- **Graph Traversal Agents**: AI agents that intelligently navigate dependency graphs
- **Context-Aware Analysis**: Understands code context for real-world impact assessment
- **Dynamic Strategy Adaptation**: Adapts traversal patterns based on repository complexity
- **Explainable AI**: All recommendations include detailed reasoning and audit trails

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   GitHub Repo   │───▶│ Dependency      │───▶│   Neo4j Graph   │
│   Scanner       │    │ Parser          │    │   Database      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ Vulnerability   │◀───│ Graph Traversal │◀───│   AI Agents     │
│ Scanner         │    │ Agent           │    │   (OpenAI)      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ Remediation     │◀───│ Impact Analysis │◀───│ Comprehensive   │
│ Engine          │    │ & Risk Scoring  │    │   Reports       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 📋 Prerequisites

- **Python 3.8+**
- **Neo4j Database** (5.15.0+)
- **OpenAI API Key** (for AI-powered analysis)
- **GitHub Token** (optional, for enhanced API access)

## 🛠️ Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/graph-rag.git
   cd graph-rag
   ```

2. **Create and activate virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up Neo4j Database**
   ```bash
   # Using Docker (recommended)
   docker run \
     --name neo4j \
     -p 7474:7474 -p 7687:7687 \
     -e NEO4J_AUTH=neo4j/password \
     -e NEO4J_PLUGINS='["apoc"]' \
     neo4j:5.15.0
   ```

5. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

## ⚙️ Configuration

Create a `.env` file with the following variables:

```env
# Neo4j Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# OpenAI Configuration
OPENAI_API_KEY=your_openai_api_key_here

# GitHub Configuration (optional)
GITHUB_TOKEN=your_github_token_here
```

## 🚀 Quick Start

### 1. Basic Dependency Scanning

```python
from dependency_scanner import GitHubDependencyScanner

# Initialize scanner
scanner = GitHubDependencyScanner(
    neo4j_uri="bolt://localhost:7687",
    neo4j_user="neo4j",
    neo4j_password="password"
)

# Scan a repository
report = scanner.scan_repository("https://github.com/pallets/flask")
print(f"Scanned {report['summary']['total_files']} files")
print(f"Found {report['summary']['total_dependencies']} dependencies")
```

### 2. Vulnerability Analysis

```python
from vulnerability_system import VulnerabilityAnalysisSystem

# Initialize vulnerability system
vuln_system = VulnerabilityAnalysisSystem(
    neo4j_uri="bolt://localhost:7687",
    neo4j_user="neo4j",
    neo4j_password="password",
    openai_api_key="your_openai_api_key"
)

# Analyze vulnerabilities
analysis = await vuln_system.analyze_repository_vulnerabilities("pallets/flask")
print(f"Found {len(analysis['vulnerabilities'])} vulnerabilities")
```

### 3. Run System Tests

```bash
# Run all tests
python test_vulnerability_system.py

# Run specific test
python -m pytest test_vulnerability_system.py::TestVulnerabilitySystem::test_1_vulnerability_system_initialization
```

## 📖 Usage Examples

### Dependency Graph Visualization

After scanning a repository, you can visualize the dependency graph in Neo4j Browser:

1. Open Neo4j Browser at `http://localhost:7474`
2. Login with `neo4j/password`
3. Run queries like:
   ```cypher
   // View all files and their dependencies
   MATCH (f:File)-[r:IMPORTS]->(t:File)
   RETURN f, r, t LIMIT 25
   
   // Find files with most dependencies
   MATCH (f:File)-[r:IMPORTS]->()
   RETURN f.path, count(r) as dependency_count
   ORDER BY dependency_count DESC LIMIT 10
   ```

### Vulnerability Analysis Workflow

```python
import asyncio
from vulnerability_system import VulnerabilityAnalysisSystem

async def analyze_vulnerabilities():
    system = VulnerabilityAnalysisSystem(
        neo4j_uri="bolt://localhost:7687",
        neo4j_user="neo4j",
        neo4j_password="password",
        openai_api_key="your_openai_api_key"
    )
    
    # Complete vulnerability analysis
    results = await system.analyze_repository_vulnerabilities("your-repo/name")
    
    # Access results
    for vuln in results['vulnerabilities']:
        print(f"Vulnerability: {vuln['id']}")
        print(f"Severity: {vuln['severity']}")
        print(f"Affected files: {len(vuln['affected_files'])}")
        
        for recommendation in vuln['remediation_recommendations']:
            print(f"  - {recommendation['description']}")

# Run the analysis
asyncio.run(analyze_vulnerabilities())
```

## 🧪 Testing

The project includes comprehensive test suites:

```bash
# Run dependency scanner tests
python test_scanner.py

# Run vulnerability system tests
python test_vulnerability_system.py

# Run with pytest
pytest test_vulnerability_system.py -v
```

### Test Coverage

- ✅ System initialization and configuration
- ✅ Dependency parsing and graph building
- ✅ Vulnerability scanning and analysis
- ✅ AI agent functionality
- ✅ Remediation engine
- ✅ Complete workflow integration
- ✅ Data structure validation

## 📊 Supported File Types

| Language | Extensions | Package Files |
|----------|------------|---------------|
| Python | `.py` | `requirements.txt`, `setup.py`, `pyproject.toml` |
| JavaScript | `.js`, `.jsx` | `package.json` |
| TypeScript | `.ts`, `.tsx` | `package.json` |
| Java | `.java` | `pom.xml`, `build.gradle` |
| Go | `.go` | `go.mod` |
| Rust | `.rs` | `Cargo.toml` |
| PHP | `.php` | `composer.json` |
| Ruby | `.rb` | `Gemfile` |

## 🔧 API Reference

### GitHubDependencyScanner

Main class for scanning GitHub repositories and building dependency graphs.

```python
class GitHubDependencyScanner:
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str, github_token: str = None)
    def scan_repository(self, repo_url: str, branch: str = "main") -> Dict[str, Any]
    def get_dependency_graph(self, repo_name: str) -> Dict[str, Any]
    def monitor_repository_changes(self, repo_url: str, branch: str = "main") -> Dict[str, Any]
```

### VulnerabilityAnalysisSystem

Main class for vulnerability analysis and remediation.

```python
class VulnerabilityAnalysisSystem:
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str, openai_api_key: str)
    async def analyze_repository_vulnerabilities(self, repo_name: str) -> Dict[str, Any]
    def get_vulnerability_graph(self, repo_name: str) -> Dict[str, Any]
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run linting
flake8 .

# Run type checking
mypy .

# Run tests with coverage
pytest --cov=. --cov-report=html
```



