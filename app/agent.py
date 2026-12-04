# Adapted from google/adk-python contributing/samples/multi_agent/hello_world_ma/agent.py
# at v2.14.0. Modified by this project: see spec 202612042114TW.
#
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import secrets
from pathlib import Path

from google.adk.agents import Agent
from google.adk.apps.app import App
from google.adk.models.anthropic_llm import AnthropicLlm
from pydantic import BaseModel, Field

from .governance import GovernancePlugin

REPO = Path(__file__).parent.parent
MODEL_ID = 'claude-haiku-5-5'


def roll_die(sides: int) -> dict[str, str | int]:
  """Rolls a die and returns the result.

  Args:
    sides: The number of sides on the die, at least 1.

  Returns:
    A dict with a `status` key, and a `roll` key from 1 to `sides`, or an `error` key.
  """
  if sides < 1:
    return {'status': 'error', 'error': f'A die needs at least 1 side, not {sides}.'}
  return {'status': 'success', 'roll': secrets.randbelow(sides) + 1}


def check_prime(nums: list[int]) -> dict[str, str | list[int]]:
  """Checks which of the given numbers are prime.

  Args:
    nums: The numbers to check.

  Returns:
    A dict with a `status` key and a `primes` key listing the primes in `nums`, in input
    order without duplicates.
  """
  primes = [
    n for n in dict.fromkeys(nums) if n > 1 and all(n % i for i in range(2, int(n**0.5) + 1))
  ]
  return {'status': 'success', 'primes': primes}


class RollRequest(BaseModel):
  sides: int = Field(description='The number of sides on the die to roll.')


class PrimeRequest(BaseModel):
  nums: list[int] = Field(description='The numbers to check for primality.')


# Each sub-agent is called as a tool and sees only its validated input (SPEC-001): no
# conversation history, and no transfer to any other agent.
roll_agent = Agent(
  name='roll_agent',
  description='Rolls one die with a given number of sides. It does not check primes.',
  instruction="""
    You are responsible for rolling dice based on the request.
    You must call the roll_die tool with the number of sides as an integer.
  """,
  tools=[roll_die],
  mode='single_turn',
  input_schema=RollRequest,
  include_contents='none',
  disallow_transfer_to_parent=True,
  disallow_transfer_to_peers=True,
)

prime_agent = Agent(
  name='prime_agent',
  description='Checks which of a list of numbers are prime. It does not roll dice.',
  instruction="""
    You are responsible for checking whether numbers are prime.
    You must call the check_prime tool with a list of integers.
    Never attempt to determine prime numbers manually.
  """,
  tools=[check_prime],
  mode='single_turn',
  input_schema=PrimeRequest,
  include_contents='none',
  disallow_transfer_to_parent=True,
  disallow_transfer_to_peers=True,
)

root_agent = Agent(
  name='root_agent',
  model=AnthropicLlm(model=MODEL_ID),
  description='DicePrimeBot: talks to the user, and rolls dice and checks primes via sub-agents.',
  instruction="""
    You are DicePrimeBot, a helpful assistant that can roll dice and check if numbers are prime.
    You call the roll_agent tool to roll dice and the prime_agent tool to check primes.
    You never transfer or delegate the conversation to another agent.
    Follow these steps:
    1. If the user asks to roll a die, call roll_agent with the number of sides.
    2. If the user asks to check primes, call prime_agent with the numbers.
    3. If the user asks to roll a die and then check if the result is prime, call roll_agent
       first, then call prime_agent with the number it rolled.
    Always clarify the results before proceeding.
  """,
  sub_agents=[roll_agent, prime_agent],
)

# ADK's loader reads `app` first. Building the plugin here makes the agent fail closed at import.
app = App(name='app', root_agent=root_agent, plugins=[GovernancePlugin(REPO)])
