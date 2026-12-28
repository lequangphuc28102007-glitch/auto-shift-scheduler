import os

from redis import Redis
from rq import Worker

if __name__ == "__main__":
    connection = Redis.from_url(os.environ["REDIS_URL"])
    Worker(["solver_jobs"], connection=connection).work()
