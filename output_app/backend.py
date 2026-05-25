# backend.py

import db

# Ensure database is initialized when backend is imported
db.init_db()

def add_note(title, content):
    """
    Adds a new note to the database.

    Args:
        title (str): The title of the note.
        content (str): The content of the note.

    Returns:
        bool: True if the note was added successfully, False otherwise.
    """
    try:
        db.create_note(title, content)
        return True
    except Exception as e:
        print(f"Error adding note: {e}")
        return False

def list_notes():
    """
    Lists all notes from the database.

    Returns:
        list of dict: A list of dictionaries, each representing a note.
    """
    try:
        return db.list_notes()
    except Exception as e:
        print(f"Error listing notes: {e}")
        return []

def delete_note(note_id):
    """
    Deletes a note from the database by ID.

    Args:
        note_id (int): The ID of the note to be deleted.

    Returns:
        bool: True if the note was deleted successfully, False otherwise.
    """
    try:
        db.delete_note(note_id)
        return True
    except Exception as e:
        print(f"Error deleting note: {e}")
        return False

def search_notes(query):
    """
    Searches for notes by title or content.

    Args:
        query (str): The query string to search for in note titles and contents.

    Returns:
        list of dict: A list of dictionaries, each representing a matching note.
    """
    try:
        return db.search_notes(query)
    except Exception as e:
        print(f"Error searching notes: {e}")
        return []

# Helper function to ensure the database is initialized
def initialize_database():
    """
    Initializes the database schema if it doesn't exist.
    """
    try:
        db.init_db()
    except Exception as e:
        print(f"Error initializing database: {e}")

# Example usage for testing purposes
if __name__ == "__main__":
    initialize_database()
    add_note("Test Note", "This is a test note.")
    notes = list_notes()
    print(notes)
    delete_note(1)