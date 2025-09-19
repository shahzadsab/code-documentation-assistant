#!/usr/bin/env python3
import click
from .core import DocumentationAssistant

@click.group()
def cli():
    """Code Documentation Assistant - Generate and improve code documentation"""
    pass

def common_options(f):
    """Decorator to add common options to commands"""
    f = click.option('--root-dir', default='.', help='Root directory of the codebase')(f)
    f = click.option('--config', default='doc_config.yaml', help='Configuration file')(f)
    return f

@cli.command()
@common_options
def index(root_dir, config):
    """Index the codebase for documentation generation"""
    assistant = DocumentationAssistant(root_dir=root_dir, config_path=config)
    click.echo("🔍 Indexing codebase...")
    stats = assistant.index_codebase()
    click.echo(f"✅ Indexed {stats['files']} files with {stats['tokens']} tokens")

@cli.command()
@common_options
@click.option('--target', default='.', help='File or directory to document')
@click.option('--output', default='docs', help='Output directory for documentation')
@click.option('--force', is_flag=True, help='Regenerate existing documentation')
def generate(root_dir, config, target, output, force):
    """Generate documentation for code"""
    assistant = DocumentationAssistant(root_dir=root_dir, config_path=config)
    click.echo(f"📝 Generating documentation for {target}...")
    stats = assistant.generate_docs(target, output_dir=output, force=force)
    click.echo(f"✅ Generated {stats['files']} documentation files")
    if stats['improved']:
        click.echo(f"✨ Improved {stats['improved']} existing docstrings")

@cli.command()
@common_options
@click.option('--target', default='.', help='File or directory to check')
def check(root_dir, config, target):
    """Check documentation quality and consistency"""
    assistant = DocumentationAssistant(root_dir=root_dir, config_path=config)
    click.echo("🔍 Checking documentation quality...")
    report = assistant.check_consistency(target)
    
    # Display report
    click.echo("\nDocumentation Quality Report:")
    click.echo(f"✅ Complete: {report['complete']}/{report['total']} files")
    click.echo(f"⚠️  Needs Improvement: {report['needs_improvement']}")
    click.echo(f"❌ Missing: {report['missing']}")
    
    if report['inconsistent']:
        click.echo("\nInconsistencies found:")
        for issue in report['inconsistent'][:5]:
            click.echo(f"  • {issue['file']}:{issue['line']} - {issue['issue']}")

# #!/usr/bin/env python3
# import click
# # Import from same package using relative imports
# from .core import DocumentationAssistant  # ← Changed from 'documentation_assistant import ...'

# @click.group()
# @click.option('--root-dir', default='.', help='Root directory of the codebase')
# @click.option('--config', default='doc_config.yaml', help='Configuration file')
# @click.pass_context
# def cli(ctx, root_dir, config):
#     """Code Documentation Assistant - Generate and improve code documentation"""
#     ctx.ensure_object(dict)
#     ctx.obj['assistant'] = DocumentationAssistant(
#         root_dir=root_dir,
#         config_path=config
#     )



# @cli.command()
# @click.pass_context
# def index(ctx):
#     """Index the codebase for documentation generation"""
#     assistant = ctx.obj['assistant']
#     click.echo("🔍 Indexing codebase...")
#     stats = assistant.index_codebase()
#     click.echo(f"✅ Indexed {stats['files']} files with {stats['tokens']} tokens")

# @cli.command()
# @click.option('--target', default='.', help='File or directory to document')
# @click.option('--output', default='docs', help='Output directory for documentation')
# @click.option('--force', is_flag=True, help='Regenerate existing documentation')
# @click.pass_context
# def generate(ctx, target, output, force):
#     """Generate documentation for code"""
#     assistant = ctx.obj['assistant']
#     click.echo(f"📝 Generating documentation for {target}...")
#     stats = assistant.generate_docs(target, output_dir=output, force=force)
#     click.echo(f"✅ Generated {stats['files']} documentation files")
#     if stats['improved']:
#         click.echo(f"✨ Improved {stats['improved']} existing docstrings")

# @cli.command()
# @click.option('--target', default='.', help='File or directory to check')
# @click.pass_context
# def check(ctx, target):
#     """Check documentation quality and consistency"""
#     assistant = ctx.obj['assistant']
#     click.echo("🔍 Checking documentation quality...")
#     report = assistant.check_consistency(target)
    
#     # Display report
#     click.echo("\nDocumentation Quality Report:")
#     click.echo(f"✅ Complete: {report['complete']}/{report['total']} files")
#     click.echo(f"⚠️  Needs Improvement: {report['needs_improvement']}")
#     click.echo(f"❌ Missing: {report['missing']}")
    
#     if report['inconsistent']:
#         click.echo("\nInconsistencies found:")
#         for issue in report['inconsistent'][:5]:  # Show first 5
#             click.echo(f"  • {issue['file']}:{issue['line']} - {issue['issue']}")

# if __name__ == '__main__':
#     cli(obj={})