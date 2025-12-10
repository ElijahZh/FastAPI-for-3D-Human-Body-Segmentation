import { Box, Button, Flex, Text } from "@chakra-ui/react";
import { Link } from "@tanstack/react-router";
import { FaUserAstronaut } from "react-icons/fa";

const UserLogin = () => {
  return (
    <>
      {/* Desktop */}
      <Flex>
        <Link to="/login">
          <Button data-testid="user-menu" variant="solid" maxW="sm" truncate>
            <FaUserAstronaut fontSize="18" />
            <Text>Login</Text>
          </Button>
        </Link>
      </Flex>
    </>
  );
};

export default UserLogin;
