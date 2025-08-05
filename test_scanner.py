#!/usr/bin/env python3
"""
Test script for the GitHub Dependency Scanner
"""

import os
import sys
from dependency_scanner import GitHubDependencyScanner

def main():
    """Test the dependency scanner with a real GitHub repository"""
    
    # Neo4j connection settings (matching our Docker setup)
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "password"
    
    # Optional: GitHub token for better API access
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")  # Set this if you have a GitHub token
    
    # Test repository - using a popular, well-structured Python project
    TEST_REPO = "https://github.com/pallets/flask"
    
    print("🚀 Starting GitHub Dependency Scanner Test")
    print("=" * 50)
    print(f"Neo4j URI: {NEO4J_URI}")
    print(f"Test Repository: {TEST_REPO}")
    print(f"GitHub Token: {'✅ Set' if GITHUB_TOKEN else '❌ Not set (using public access)'}")
    print()
    
    try:
        # Initialize scanner
        print("📡 Initializing dependency scanner...")
        scanner = GitHubDependencyScanner(
            neo4j_uri=NEO4J_URI,
            neo4j_user=NEO4J_USER,
            neo4j_password=NEO4J_PASSWORD,
            github_token=GITHUB_TOKEN
        )
        
        # Scan repository
        print(f"🔍 Scanning repository: {TEST_REPO}")
        print("This may take a few minutes...")
        
        report = scanner.scan_repository(TEST_REPO, branch="main")
        
        # Display results
        print("\n✅ Scan completed successfully!")
        print("=" * 50)
        print("📊 SCAN RESULTS:")
        print(f"Repository: {report['repository']['full_name']}")
        print(f"Files scanned: {report['summary']['total_files']}")
        print(f"Dependencies found: {report['summary']['total_dependencies']}")
        print(f"Package dependencies: {report['summary']['total_package_dependencies']}")
        
        print(f"\n📁 File types found:")
        for file_type, count in report['summary']['file_types'].items():
            print(f"  - {file_type}: {count} files")
        
        print(f"\n🔗 Dependency types found:")
        for dep_type, count in report['summary']['dependency_types'].items():
            print(f"  - {dep_type}: {count} dependencies")
        
        print(f"\n📦 Package files parsed:")
        for package_file in report['summary']['package_files']:
            print(f"  - {package_file}")
        
        # Show some example dependencies
        if report['dependencies']:
            print(f"\n🔍 Sample dependencies found:")
            for i, dep in enumerate(report['dependencies'][:5]):  # Show first 5
                print(f"  {i+1}. {dep['source_file']} -> {dep['target_module']} ({dep['type']})")
        
        # Test retrieving the graph
        print(f"\n🗄️ Testing graph retrieval...")
        graph = scanner.get_dependency_graph(report['repository']['full_name'])
        if graph:
            print(f"✅ Successfully retrieved dependency graph!")
            print(f"   Files in graph: {len(graph['files'])}")
            print(f"   Packages in graph: {len(graph['packages'])}")
        
        print("\n🎉 Test completed successfully!")
        print("\n💡 Next steps:")
        print("1. Open Neo4j Browser at http://localhost:7474")
        print("2. Login with neo4j/password")
        print("3. Run: MATCH (n) RETURN n LIMIT 25")
        print("4. Explore the dependency graph!")
        
    except Exception as e:
        print(f"❌ Error during scan: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    finally:
        # Clean up
        if 'scanner' in locals():
            scanner.close()
    
    return 0

if __name__ == "__main__":
    sys.exit(main()) 