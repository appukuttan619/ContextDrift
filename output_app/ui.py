import click
from backend import add_note, list_notes, delete_note, search_notes

@click.group()
def cli():
    pass

@cli.command('add')
@click.argument('title')
@click.option('--content', prompt=True, help='Content of the note.')
def add(title, content):
    """Add a new note."""
    try:
        add_note(title, content)
        click.echo(f"Note '{title}' added successfully.")
    except Exception as e:
        click.echo(f"Error adding note: {e}", err=True)

@cli.command('list')
@click.option('--all', is_flag=True, help='List all notes.')
def list_notes_command(all):
    """List all notes."""
    try:
        notes = list_notes()
        if all:
            for note in notes:
                click.echo(f"{note['id']}: {note['title']} - {note['content']}")
        else:
            click.echo("Listing up to 5 latest notes:")
            for note in notes[:5]:
                click.echo(f"{note['id']}: {note['title']}")
    except Exception as e:
        click.echo(f"Error listing notes: {e}", err=True)

@cli.command('delete')
@click.argument('id', type=int)
def delete(id):
    """Delete a note by ID."""
    try:
        delete_note(id)
        click.echo(f"Note with ID {id} deleted successfully.")
    except Exception as e:
        click.echo(f"Error deleting note: {e}", err=True)

@cli.command('search')
@click.argument('query', type=str)
def search(query):
    """Search notes by title or content."""
    try:
        results = search_notes(query)
        if results:
            for result in results:
                click.echo(f"{result['id']}: {result['title']} - {result['content']}")
        else:
            click.echo("No notes found matching the query.")
    except Exception as e:
        click.echo(f"Error searching notes: {e}", err=True)

if __name__ == '__main__':
    cli()