import os
import re
import json
import ast
import asyncio
import aiohttp
import logging
from typing import Dict, List, Set, Tuple, Optional, Any
from pathlib import Path
from urllib.parse import urlparse
from dataclasses import dataclass
from datetime import datetime
import subprocess
import tempfile
import shutil

from neo4j import GraphDatabase
from github import Github
import yaml
import toml

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class Dependency:
    """Represents a dependency relationship"""
    source_file: str
    target_module: str
    dependency_type: str  # 'direct_import', 'relative_import', 'external_package'
    line_number: int
    import_statement: str
    metadata: Dict[str, Any] = None

@dataclass
class FileInfo:
    """Represents a file in the repository"""
    path: str  # Absolute path for file reading
    relative_path: str  # Relative path for display
    file_type: str
    size: int
    last_modified: datetime
    dependencies: List[Dependency] = None

class GitHubDependencyScanner:
    """Scans GitHub repositories and builds dependency graphs using Neo4j"""
    
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str, github_token: str = None):
        """
        Initialize the dependency scanner
        
        Args:
            neo4j_uri: Neo4j database URI
            neo4j_user: Neo4j username
            neo4j_password: Neo4j password
            github_token: GitHub API token (optional)
        """
        self.driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        self.github_token = github_token
        self.github_client = Github(github_token) if github_token else None
        
        # File extensions to scan
        self.supported_extensions = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.jsx': 'javascript',
            '.tsx': 'typescript',
            '.java': 'java',
            '.go': 'go',
            '.rs': 'rust',
            '.php': 'php',
            '.rb': 'ruby'
        }
        
        # Patterns for different dependency types
        self.import_patterns = {
            'python': {
                'direct_import': r'^(?:from\s+(\w+(?:\.\w+)*)\s+import|import\s+(\w+(?:\.\w+)*))',
                'relative_import': r'^(?:from\s+([.]+\w+(?:\.\w+)*)\s+import|import\s+([.]+\w+(?:\.\w+)*))',
                'external_package': r'^(?:from\s+(\w+)\s+import|import\s+(\w+))'
            },
            'javascript': {
                'direct_import': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([^\'"]+)[\'"]|require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\))',
                'relative_import': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([.]/[^\'"]+)[\'"]|require\s*\(\s*[\'"]([.]/[^\'"]+)[\'"]\s*\))',
                'external_package': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([^./][^\'"]*)[\'"]|require\s*\(\s*[\'"]([^./][^\'"]*)[\'"]\s*\))'
            },
            'typescript': {
                'direct_import': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([^\'"]+)[\'"]|require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\))',
                'relative_import': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([.]/[^\'"]+)[\'"]|require\s*\(\s*[\'"]([.]/[^\'"]+)[\'"]\s*\))',
                'external_package': r'^(?:import\s+(?:\{[^}]*\}\s+from\s+)?[\'"]([^./][^\'"]*)[\'"]|require\s*\(\s*[\'"]([^./][^\'"]*)[\'"]\s*\))'
            }
        }
        
        # Initialize Neo4j schema
        self._setup_neo4j_schema()
    
    def _setup_neo4j_schema(self):
        """Setup Neo4j database schema with constraints and indexes"""
        with self.driver.session() as session:
            # Create constraints
            session.run("CREATE CONSTRAINT file_path IF NOT EXISTS FOR (f:File) REQUIRE f.path IS UNIQUE")
            session.run("CREATE CONSTRAINT module_name IF NOT EXISTS FOR (m:Module) REQUIRE m.name IS UNIQUE")
            session.run("CREATE CONSTRAINT package_name IF NOT EXISTS FOR (p:Package) REQUIRE p.name IS UNIQUE")
            
            # Create indexes
            session.run("CREATE INDEX file_type IF NOT EXISTS FOR (f:File) ON (f.file_type)")
            session.run("CREATE INDEX dependency_type IF NOT EXISTS FOR (d:Dependency) ON (d.type)")
            session.run("CREATE INDEX repository_name IF NOT EXISTS FOR (r:Repository) ON (r.name)")
    
    def scan_repository(self, repo_url: str, branch: str = "main") -> Dict[str, Any]:
        """
        Scan a GitHub repository for dependencies
        
        Args:
            repo_url: GitHub repository URL
            branch: Branch to scan (default: main)
            
        Returns:
            Dictionary containing scan results
        """
        logger.info(f"Starting dependency scan for repository: {repo_url}")
        
        # Parse repository information
        repo_info = self._parse_repo_url(repo_url)
        if not repo_info:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        
        # Clone repository
        repo_path = self._clone_repository(repo_info, branch)
        
        try:
            # Scan files
            files = self._scan_files(repo_path)
            
            # Parse dependencies
            dependencies = self._parse_dependencies(files)
            
            # Parse package files
            package_dependencies = self._parse_package_files(repo_path)
            
            # Store in Neo4j
            self._store_dependency_graph(repo_info, files, dependencies, package_dependencies)
            
            # Generate report
            report = self._generate_scan_report(repo_info, files, dependencies, package_dependencies)
            
            logger.info(f"Dependency scan completed for {repo_info['name']}")
            return report
            
        finally:
            # Cleanup
            if os.path.exists(repo_path):
                shutil.rmtree(repo_path)
    
    def _parse_repo_url(self, repo_url: str) -> Optional[Dict[str, str]]:
        """Parse GitHub repository URL to extract owner and name"""
        try:
            parsed = urlparse(repo_url)
            if parsed.netloc in ['github.com', 'www.github.com']:
                path_parts = parsed.path.strip('/').split('/')
                if len(path_parts) >= 2:
                    return {
                        'owner': path_parts[0],
                        'name': path_parts[1],
                        'full_name': f"{path_parts[0]}/{path_parts[1]}"
                    }
        except Exception as e:
            logger.error(f"Error parsing repository URL: {e}")
        return None
    
    def _clone_repository(self, repo_info: Dict[str, str], branch: str) -> str:
        """Clone repository to temporary directory"""
        temp_dir = tempfile.mkdtemp()
        repo_path = os.path.join(temp_dir, repo_info['name'])
        
        # Use GitHub API to get clone URL
        if self.github_client:
            try:
                repo = self.github_client.get_repo(repo_info['full_name'])
                clone_url = repo.clone_url
            except Exception as e:
                logger.warning(f"Could not get repository info via API: {e}")
                clone_url = f"https://github.com/{repo_info['full_name']}.git"
        else:
            clone_url = f"https://github.com/{repo_info['full_name']}.git"
        
        # Clone repository
        try:
            subprocess.run([
                'git', 'clone', '--depth', '1', '--branch', branch, 
                clone_url, repo_path
            ], check=True, capture_output=True)
            logger.info(f"Repository cloned to {repo_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Failed to clone repository: {e.stderr.decode()}")
        
        return repo_path
    
    def _scan_files(self, repo_path: str) -> List[FileInfo]:
        """Scan repository for supported files"""
        files = []
        
        for root, dirs, filenames in os.walk(repo_path):
            # Skip hidden directories and common exclusions
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', '.git']]
            
            for filename in filenames:
                file_path = os.path.join(root, filename)
                file_ext = os.path.splitext(filename)[1].lower()
                
                if file_ext in self.supported_extensions:
                    try:
                        stat = os.stat(file_path)
                        relative_path = os.path.relpath(file_path, repo_path)
                        
                        file_info = FileInfo(
                            path=file_path,  # Store absolute path for file reading
                            relative_path=relative_path,  # Store relative path for display
                            file_type=self.supported_extensions[file_ext],
                            size=stat.st_size,
                            last_modified=datetime.fromtimestamp(stat.st_mtime),
                            dependencies=[]
                        )
                        files.append(file_info)
                    except Exception as e:
                        logger.warning(f"Error processing file {file_path}: {e}")
        
        logger.info(f"Found {len(files)} supported files")
        return files
    
    def _parse_dependencies(self, files: List[FileInfo]) -> List[Dependency]:
        """Parse dependencies from source files"""
        dependencies = []
        
        for file_info in files:
            try:
                file_dependencies = self._parse_file_dependencies(file_info)
                dependencies.extend(file_dependencies)
                file_info.dependencies = file_dependencies
            except Exception as e:
                logger.warning(f"Error parsing dependencies for {file_info.path}: {e}")
        
        logger.info(f"Parsed {len(dependencies)} dependencies from source files")
        return dependencies
    
    def _parse_file_dependencies(self, file_info: FileInfo) -> List[Dependency]:
        """Parse dependencies from a single file"""
        dependencies = []
        
        try:
            # Use absolute path for file reading
            with open(file_info.path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            lines = content.split('\n')
            
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                
                # Skip comments and empty lines
                if not line or line.startswith('#'):
                    continue
                
                # Parse based on file type
                if file_info.file_type == 'python':
                    deps = self._parse_python_imports(line, line_num, file_info.path, file_info.relative_path)
                elif file_info.file_type in ['javascript', 'typescript']:
                    deps = self._parse_js_imports(line, line_num, file_info.path, file_info.relative_path)
                else:
                    # Basic pattern matching for other languages
                    deps = self._parse_generic_imports(line, line_num, file_info.path, file_info.file_type, file_info.relative_path)
                
                dependencies.extend(deps)
                
        except Exception as e:
            logger.warning(f"Error reading file {file_info.path}: {e}")
        
        return dependencies
    
    def _parse_python_imports(self, line: str, line_num: int, file_path: str, relative_path: str) -> List[Dependency]:
        """Parse Python import statements"""
        dependencies = []
        
        try:
            # Use AST for more accurate parsing
            tree = ast.parse(line)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        module_name = alias.name
                        dependency_type = self._classify_python_dependency(module_name)
                        
                        dep = Dependency(
                            source_file=relative_path,
                            target_module=module_name,
                            dependency_type=dependency_type,
                            line_number=line_num,
                            import_statement=line,
                            metadata={'alias': alias.asname}
                        )
                        dependencies.append(dep)
                
                elif isinstance(node, ast.ImportFrom):
                    module_name = node.module or ''
                    dependency_type = self._classify_python_dependency(module_name)
                    
                    dep = Dependency(
                        source_file=relative_path,
                        target_module=module_name,
                        dependency_type=dependency_type,
                        line_number=line_num,
                        import_statement=line,
                        metadata={'imports': [name.name for name in node.names]}
                    )
                    dependencies.append(dep)
        
        except SyntaxError:
            # Fallback to regex parsing for invalid syntax
            for pattern_name, pattern in self.import_patterns['python'].items():
                match = re.match(pattern, line)
                if match:
                    module_name = match.group(1) or match.group(2)
                    if module_name:
                        dependency_type = self._classify_python_dependency(module_name)
                        
                        dep = Dependency(
                            source_file=file_info.relative_path,
                            target_module=module_name,
                            dependency_type=dependency_type,
                            line_number=line_num,
                            import_statement=line
                        )
                        dependencies.append(dep)
        
        return dependencies
    
    def _parse_js_imports(self, line: str, line_num: int, file_path: str, relative_path: str) -> List[Dependency]:
        """Parse JavaScript/TypeScript import statements"""
        dependencies = []
        
        for pattern_name, pattern in self.import_patterns['javascript'].items():
            match = re.match(pattern, line)
            if match:
                module_name = match.group(1) or match.group(2)
                if module_name:
                    dependency_type = self._classify_js_dependency(module_name)
                    
                    dep = Dependency(
                        source_file=relative_path,
                        target_module=module_name,
                        dependency_type=dependency_type,
                        line_number=line_num,
                        import_statement=line
                    )
                    dependencies.append(dep)
        
        return dependencies
    
    def _parse_generic_imports(self, line: str, line_num: int, file_path: str, file_type: str, relative_path: str) -> List[Dependency]:
        """Parse imports for other file types using basic patterns"""
        dependencies = []
        
        # Basic import patterns for other languages
        import_patterns = {
            'java': r'import\s+([\w.]+)',
            'go': r'import\s+(?:"([^"]+)"|`([^`]+)`|([\w./]+))',
            'rust': r'use\s+([\w:]+)',
            'php': r'(?:use|require|include)\s+([\w./]+)',
            'ruby': r'require\s+[\'"]([^\'"]+)[\'"]'
        }
        
        if file_type in import_patterns:
            pattern = import_patterns[file_type]
            matches = re.findall(pattern, line)
            
            for match in matches:
                module_name = match if isinstance(match, str) else match[0] if match[0] else match[1] if len(match) > 1 else ''
                if module_name:
                    dep = Dependency(
                        source_file=relative_path,
                        target_module=module_name,
                        dependency_type='external_package',
                        line_number=line_num,
                        import_statement=line
                    )
                    dependencies.append(dep)
        
        return dependencies
    
    def _classify_python_dependency(self, module_name: str) -> str:
        """Classify Python dependency type"""
        if not module_name:
            return 'unknown'
        
        if module_name.startswith('.'):
            return 'relative_import'
        elif '.' in module_name:
            return 'direct_import'
        else:
            return 'external_package'
    
    def _classify_js_dependency(self, module_name: str) -> str:
        """Classify JavaScript/TypeScript dependency type"""
        if not module_name:
            return 'unknown'
        
        if module_name.startswith('./') or module_name.startswith('../'):
            return 'relative_import'
        elif '/' in module_name or module_name.startswith('@'):
            return 'direct_import'
        else:
            return 'external_package'
    
    def _parse_package_files(self, repo_path: str) -> Dict[str, List[Dict[str, Any]]]:
        """Parse package dependency files"""
        package_deps = {}
        
        # Python requirements
        requirements_files = ['requirements.txt', 'requirements-dev.txt', 'setup.py', 'pyproject.toml']
        for req_file in requirements_files:
            req_path = os.path.join(repo_path, req_file)
            if os.path.exists(req_path):
                deps = self._parse_python_package_file(req_path)
                package_deps[req_file] = deps
        
        # Node.js package.json
        package_json_path = os.path.join(repo_path, 'package.json')
        if os.path.exists(package_json_path):
            deps = self._parse_node_package_file(package_json_path)
            package_deps['package.json'] = deps
        
        # Go go.mod
        go_mod_path = os.path.join(repo_path, 'go.mod')
        if os.path.exists(go_mod_path):
            deps = self._parse_go_package_file(go_mod_path)
            package_deps['go.mod'] = deps
        
        # Rust Cargo.toml
        cargo_toml_path = os.path.join(repo_path, 'Cargo.toml')
        if os.path.exists(cargo_toml_path):
            deps = self._parse_rust_package_file(cargo_toml_path)
            package_deps['Cargo.toml'] = deps
        
        logger.info(f"Parsed package dependencies from {len(package_deps)} files")
        return package_deps
    
    def _parse_python_package_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Python package files"""
        deps = []
        
        try:
            if file_path.endswith('.txt'):
                # requirements.txt
                with open(file_path, 'r') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            # Parse package name and version
                            parts = line.split('==')
                            if len(parts) == 2:
                                deps.append({
                                    'name': parts[0].strip(),
                                    'version': parts[1].strip(),
                                    'type': 'python_package'
                                })
            
            elif file_path.endswith('.toml'):
                # pyproject.toml
                with open(file_path, 'r') as f:
                    data = toml.load(f)
                    if 'project' in data and 'dependencies' in data['project']:
                        dependencies = data['project']['dependencies']
                        if isinstance(dependencies, list):
                            for dep in dependencies:
                                if isinstance(dep, str):
                                    parts = dep.split('>=')
                                    deps.append({
                                        'name': parts[0].strip(),
                                        'version': parts[1].strip() if len(parts) > 1 else 'latest',
                                        'type': 'python_package'
                                    })
                        elif isinstance(dependencies, dict):
                            for name, version in dependencies.items():
                                if isinstance(version, str):
                                    deps.append({
                                        'name': name,
                                        'version': version,
                                        'type': 'python_package'
                                    })
        
        except Exception as e:
            logger.warning(f"Error parsing Python package file {file_path}: {e}")
        
        return deps
    
    def _parse_node_package_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Node.js package.json"""
        deps = []
        
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
                
                # Dependencies
                for dep_type in ['dependencies', 'devDependencies', 'peerDependencies']:
                    if dep_type in data:
                        for name, version in data[dep_type].items():
                            deps.append({
                                'name': name,
                                'version': version,
                                'type': f'node_{dep_type[:-12]}'  # Remove 'dependencies' suffix
                            })
        
        except Exception as e:
            logger.warning(f"Error parsing package.json {file_path}: {e}")
        
        return deps
    
    def _parse_go_package_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Go go.mod file"""
        deps = []
        
        try:
            with open(file_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('require '):
                        parts = line.split()
                        if len(parts) >= 3:
                            deps.append({
                                'name': parts[1],
                                'version': parts[2],
                                'type': 'go_package'
                            })
        
        except Exception as e:
            logger.warning(f"Error parsing go.mod {file_path}: {e}")
        
        return deps
    
    def _parse_rust_package_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Rust Cargo.toml file"""
        deps = []
        
        try:
            with open(file_path, 'r') as f:
                data = toml.load(f)
                
                if 'dependencies' in data:
                    for name, dep_info in data['dependencies'].items():
                        if isinstance(dep_info, str):
                            deps.append({
                                'name': name,
                                'version': dep_info,
                                'type': 'rust_package'
                            })
                        elif isinstance(dep_info, dict) and 'version' in dep_info:
                            deps.append({
                                'name': name,
                                'version': dep_info['version'],
                                'type': 'rust_package'
                            })
        
        except Exception as e:
            logger.warning(f"Error parsing Cargo.toml {file_path}: {e}")
        
        return deps
    
    def _store_dependency_graph(self, repo_info: Dict[str, str], files: List[FileInfo], 
                               dependencies: List[Dependency], package_dependencies: Dict[str, List[Dict[str, Any]]]):
        """Store dependency graph in Neo4j"""
        with self.driver.session() as session:
            # Create repository node
            session.run("""
                MERGE (r:Repository {name: $name, owner: $owner, full_name: $full_name})
                SET r.last_scan = datetime()
            """, repo_info)
            
            # Create file nodes
            for file_info in files:
                session.run("""
                    MERGE (f:File {path: $path})
                    SET f.file_type = $file_type, f.size = $size, f.last_modified = $last_modified
                    WITH f
                    MATCH (r:Repository {full_name: $repo_name})
                    MERGE (r)-[:CONTAINS]->(f)
                """, {
                    'path': file_info.relative_path,
                    'file_type': file_info.file_type,
                    'size': file_info.size,
                    'last_modified': file_info.last_modified.isoformat(),
                    'repo_name': repo_info['full_name']
                })
            
            # Create dependency relationships
            for dep in dependencies:
                session.run("""
                    MATCH (source:File {path: $source_file})
                    MERGE (target:Module {name: $target_module})
                    MERGE (source)-[d:DEPENDS_ON]->(target)
                    SET d.type = $dependency_type,
                        d.line_number = $line_number,
                        d.import_statement = $import_statement,
                        d.metadata = $metadata
                """, {
                    'source_file': dep.source_file,
                    'target_module': dep.target_module,
                    'dependency_type': dep.dependency_type,
                    'line_number': dep.line_number,
                    'import_statement': dep.import_statement,
                    'metadata': json.dumps(dep.metadata) if dep.metadata else None
                })
            
            # Create package dependency nodes
            for package_file, deps in package_dependencies.items():
                for dep in deps:
                    session.run("""
                        MERGE (p:Package {name: $name, version: $version, type: $type})
                        WITH p
                        MATCH (r:Repository {full_name: $repo_name})
                        MERGE (r)-[:USES_PACKAGE]->(p)
                    """, {
                        'name': dep['name'],
                        'version': dep['version'],
                        'type': dep['type'],
                        'repo_name': repo_info['full_name']
                    })
        
        logger.info(f"Stored dependency graph for {repo_info['name']} in Neo4j")
    
    def _generate_scan_report(self, repo_info: Dict[str, str], files: List[FileInfo], 
                            dependencies: List[Dependency], package_dependencies: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        """Generate comprehensive scan report"""
        # Count dependencies by type
        dep_counts = {}
        for dep in dependencies:
            dep_type = dep.dependency_type
            dep_counts[dep_type] = dep_counts.get(dep_type, 0) + 1
        
        # Count files by type
        file_counts = {}
        for file_info in files:
            file_type = file_info.file_type
            file_counts[file_type] = file_counts.get(file_type, 0) + 1
        
        # Count package dependencies
        package_count = sum(len(deps) for deps in package_dependencies.values())
        
        return {
            'repository': repo_info,
            'scan_timestamp': datetime.now().isoformat(),
            'summary': {
                'total_files': len(files),
                'total_dependencies': len(dependencies),
                'total_package_dependencies': package_count,
                'file_types': file_counts,
                'dependency_types': dep_counts,
                'package_files': list(package_dependencies.keys())
            },
            'files': [
                {
                    'path': f.path,
                    'type': f.file_type,
                    'size': f.size,
                    'dependencies': len(f.dependencies or [])
                }
                for f in files
            ],
            'dependencies': [
                {
                    'source_file': d.source_file,
                    'target_module': d.target_module,
                    'type': d.dependency_type,
                    'line_number': d.line_number
                }
                for d in dependencies
            ],
            'package_dependencies': package_dependencies
        }
    
    def get_dependency_graph(self, repo_name: str) -> Dict[str, Any]:
        """Retrieve dependency graph from Neo4j"""
        with self.driver.session() as session:
            # Get repository info
            repo_result = session.run("""
                MATCH (r:Repository {full_name: $repo_name})
                RETURN r.name as name, r.owner as owner, r.last_scan as last_scan
            """, {'repo_name': repo_name})
            repo_data = repo_result.single()
            
            if not repo_data:
                return None
            
            # Get files and their dependencies
            files_result = session.run("""
                MATCH (r:Repository {full_name: $repo_name})-[:CONTAINS]->(f:File)
                OPTIONAL MATCH (f)-[d:DEPENDS_ON]->(m:Module)
                RETURN f.path as file_path, f.file_type as file_type,
                       collect({
                           target: m.name,
                           type: d.type,
                           line: d.line_number
                       }) as dependencies
            """, {'repo_name': repo_name})
            
            files = []
            for record in files_result:
                files.append({
                    'path': record['file_path'],
                    'type': record['file_type'],
                    'dependencies': [dep for dep in record['dependencies'] if dep['target']]
                })
            
            # Get package dependencies
            packages_result = session.run("""
                MATCH (r:Repository {full_name: $repo_name})-[:USES_PACKAGE]->(p:Package)
                RETURN p.name as name, p.version as version, p.type as type
            """, {'repo_name': repo_name})
            
            packages = []
            for record in packages_result:
                packages.append({
                    'name': record['name'],
                    'version': record['version'],
                    'type': record['type']
                })
            
            return {
                'repository': {
                    'name': repo_data['name'],
                    'owner': repo_data['owner'],
                    'last_scan': repo_data['last_scan']
                },
                'files': files,
                'packages': packages
            }
    
    def monitor_repository_changes(self, repo_url: str, branch: str = "main") -> Dict[str, Any]:
        """Monitor repository for changes and update dependency graph"""
        logger.info(f"Monitoring repository changes for: {repo_url}")
        
        # Get current commit hash
        repo_info = self._parse_repo_url(repo_url)
        if not repo_info:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        
        # This would typically involve:
        # 1. Getting the latest commit hash
        # 2. Comparing with stored commit hash
        # 3. If different, re-scan the repository
        # 4. Update the dependency graph
        
        # For now, we'll just re-scan the repository
        return self.scan_repository(repo_url, branch)
    
    def close(self):
        """Close Neo4j connection"""
        if self.driver:
            self.driver.close()


def main():
    """Example usage of the GitHub Dependency Scanner"""
    # Configuration
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "password"
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")  # Optional
    
    # Initialize scanner
    scanner = GitHubDependencyScanner(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, GITHUB_TOKEN)
    
    try:
        # Example repository to scan
        repo_url = "https://github.com/example/repo"
        
        # Scan repository
        report = scanner.scan_repository(repo_url)
        
        # Print summary
        print("=== Dependency Scan Report ===")
        print(f"Repository: {report['repository']['full_name']}")
        print(f"Files scanned: {report['summary']['total_files']}")
        print(f"Dependencies found: {report['summary']['total_dependencies']}")
        print(f"Package dependencies: {report['summary']['total_package_dependencies']}")
        print(f"File types: {report['summary']['file_types']}")
        print(f"Dependency types: {report['summary']['dependency_types']}")
        
        # Get dependency graph
        graph = scanner.get_dependency_graph(report['repository']['full_name'])
        if graph:
            print(f"\nDependency graph retrieved for {graph['repository']['name']}")
        
    except Exception as e:
        logger.error(f"Error during dependency scan: {e}")
    finally:
        scanner.close()


if __name__ == "__main__":
    main() 