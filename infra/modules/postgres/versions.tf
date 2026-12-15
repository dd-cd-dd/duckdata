terraform {
  required_providers {
    neon = {
      source = "neondatabase/neon"
    }
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 4.7"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}
