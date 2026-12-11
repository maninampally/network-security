from setuptools import setup, find_packages
from typing import List

def get_requirements() -> List[str]:
    """Read the requirements from a file and return them as a list."""
    requirements_lst: List[str] = []
    try:
        with open('requirements.txt', 'r') as file:
            lines = file.readlines()
            for line in lines :
                requirement = line.strip()
                if requirement and  requirement != '-e .':
                    requirements_lst.append(requirement)
    except FileNotFoundError:
        print(f"Error: The file requirements.txt was not found.")
    return requirements_lst

setup(
    name='NetworkSecrityProject',
    version='0.1.0',
    author='Manikanth',
    author_email= '131242678+maninampally@users.noreply.github.com',
    packages=find_packages(),
    install_requires=get_requirements()
)
