import argparse
from db import init_db, create_note, list_notes, delete_note, search_notes

def main():
    init_db()
    parser = argparse.ArgumentParser(description="NoteKeeper CLI App")
    subparsers = parser.add_subparsers(dest='command')

    # Add note command
    add_parser = subparsers.add_parser('add', help='Add a new note')
    add_parser.add_argument('title', type=str, help='Title of the note')
    add_parser.add_argument('content', type=str, help='Content of the note')

    # List notes command
    list_parser = subparsers.add_parser('list', help='List all notes')

    # Delete note command
    delete_parser = subparsers.add_parser('delete', help='Delete a note by ID')
    delete_parser.add_argument('note_id', type=int, help='ID of the note to delete')

    # Search notes command
    search_parser = subparsers.add_parser('search', help='Search for notes by title or content')
    search_parser.add_argument('query', type=str, help='Query string for title or content')

    args = parser.parse_args()

    if args.command == 'add':
        create_note(args.title, args.content)
        print("Note added successfully!")
    elif args.command == 'list':
        notes = list_notes()
        for note in notes:
            print(f"ID: {note[0]}, Title: {note[1]}, Content: {note[2]}")
    elif args.command == 'delete':
        delete_note(args.note_id)
        print("Note deleted successfully!")
    elif args.command == 'search':
        notes = search_notes(args.query)
        for note in notes:
            print(f"ID: {note[0]}, Title: {note[1]}, Content: {note[2]}")

if __name__ == "__main__":
    init_db()
    main()