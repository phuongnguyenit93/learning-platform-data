# Avoid assuming terminology across all test double libraries is the same

When testing a component with dependencies, teams often replace real dependencies with test doubles to control data, time, or interactions. Testing literature frequently uses terms like dummy, stub, fake, spy, and mock to describe a test double's role. However, libraries and frameworks do not always use these words in the exact same way. Some libraries call every object created with a `mock` function a mock, some provide separate APIs for stubs and spies, and some allow one object to play multiple roles depending on configuration and usage.

Therefore, do not infer meaning solely from a library function or class name. Distinguish testing concepts from specific APIs, read how the library works, and inspect what the test is actually verifying. An object called `Mock` in source code may be used as a stub to return predefined data; a `spy` in one framework may invoke the real implementation by default, whereas configuration in another framework may replace that implementation.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, understanding these roles accurately helps use JUnit, Mockito, and other tools purposefully. It also supports the Red–Green–Refactor cycle: tests stay focused on the component's contract and control dependencies in a manner matching the goal.

## Test double is the umbrella concept

A test double is an object or component introduced in place of a real dependency during testing. The name emphasizes that the object is playing a stand-in role in a test scenario. It can supply data, implement part of a contract, record interactions, or enable verifying a call.

In Gerard Meszaros's widely used classification, roles are typically described as:

| Conceptual role | Purpose | Example |
|---|---|---|
| Dummy | Passed in to satisfy a signature but unused | A placeholder parameter in a test |
| Stub | Supplies predefined answers to calls | A lookup service always returning a sample customer |
| Fake | Has a simple but working implementation | An in-memory repository |
| Spy | Records how the object was called for later inspection | A counter recording notification sends |
| Mock | Configured with interaction expectations and can verify those expectations | Verifying the payment gateway received the exact amount |

This is a classification of roles, not a list of class names every library must provide. A library might not have a class named `Stub` yet still allow configuring an object to act as a stub. Likewise, one object can both return predefined data and record calls. When reading library documentation, identify the behavior the API provides instead of forcing API names into a single textbook label.

## Distinguishing role from API name

Two separate questions should be asked:

1. **In testing terms, what job is the object doing?** Is it supplying fixed answers, providing a simple working implementation, recording calls, or verifying interaction expectations?
2. **In the specific library, which API creates and configures that object?** Does the API call the object a mock, spy, stub, or another general name? Which method configures outcomes, and which method verifies calls?

For example, if a test needs a lookup service to return customer `customer-42`, the goal may simply be supplying a predefined answer. By conceptual role, that is a stub. Yet in Mockito, the team may create a `mock(CustomerDirectory.class)` and configure `when(...).thenReturn(...)`. The API name is `mock`, while the specific usage performs the stub role.

Conversely, if a test needs to verify the notification service was called once after an order is confirmed, the team is checking a meaningful interaction. Then the call-verification API can be used to fulfill the mock or spy role depending on the library and configuration.

Avoid writing internal docs stating “the `mock()` function always creates a mock in the academic sense” or “every spy calls real methods”. Such conclusions depend on the specific API and configuration.

## How Mockito uses mock, stub, and spy

Mockito is a popular library in the Java ecosystem. JUnit organizes and runs tests; Mockito supports creating test doubles, configuring outcomes, and verifying interactions.

### Creating a mock and configuring return behavior

For example, a loyalty points service depends on `MemberDirectory`:

```java
interface MemberDirectory {
    Member findById(String memberId);
}

final class LoyaltyService {
    private final MemberDirectory directory;

    LoyaltyService(MemberDirectory directory) {
        this.directory = directory;
    }

    int pointsFor(String memberId) {
        Member member = directory.findById(memberId);
        return member.points();
    }
}
```

In a test:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class LoyaltyServiceTest {
    @Test
    void returnsPointsForTheRequestedMember() {
        MemberDirectory directory = mock(MemberDirectory.class);
        Member member = new Member("customer-42", 120);
        when(directory.findById("customer-42")).thenReturn(member);

        LoyaltyService service = new LoyaltyService(directory);

        assertEquals(120, service.pointsFor("customer-42"));
    }
}
```

Here `mock(MemberDirectory.class)` creates a mock according to Mockito's API name. The `when(...).thenReturn(...)` statement configures a predefined response, so the object performs the stub role for the `findById` call. The assertion checks the public result returned by `LoyaltyService`.

### Verifying interactions

If requirements specify an interaction is mandatory, Mockito can verify the call:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.times;

verify(directory, times(1)).findById("customer-42");
```

Now the test is verifying that the service called the dependency with the exact member ID. Do this only when the call is part of the behavior needing protection. If only the loyalty points result matters, adding verification for every internal call can couple tests to implementation details.

### Using spies in Mockito

Mockito also provides `spy()` to create a spy wrapping a real object. Spies normally invoke real methods by default and allow recording or overriding specific behaviors. For example:

```java
import java.util.ArrayList;
import java.util.List;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

List<String> names = spy(new ArrayList<>());
names.add("An");

verify(names).add("An");
```

In this example, the `add` call still executes `ArrayList` behavior while the spy enables call verification. When replacing a method on a spy, pay attention to stubbing syntax. For methods that may execute side effects when called, Mockito typically recommends `doReturn(...).when(spy)...` over `when(spy.method()).thenReturn(...)`, because the latter may call the real method during setup.

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class Counter {
    int count() {
        return 1;
    }
}

Counter spyCounter = spy(new Counter());
doReturn(10).when(spyCounter).count();
assertEquals(10, spyCounter.count());
```

The snippet illustrates overriding a method's result on a spy. `doReturn` avoids invoking the real method during configuration. Check Mockito documentation and the object type in use before applying it.

## How Python `unittest.mock` names things

In Python's standard `unittest.mock` library, common classes are `Mock` and `MagicMock`. They do not form a class hierarchy mapping one-to-one with dummy, stub, fake, spy, and mock in role-based taxonomy.

Example using `Mock` to supply a predefined response:

```python
from unittest.mock import Mock

directory = Mock()
directory.find_by_id.return_value = {"id": "customer-42", "points": 120}

member = directory.find_by_id("customer-42")

assert member["points"] == 120
directory.find_by_id.assert_called_once_with("customer-42")
```

The `Mock` object both returns data configured via `return_value` and records calls for assertions to inspect. In this example, it provides a stub role and supports interaction verification. Its class name remains `Mock`.

`unittest.mock` also offers `side_effect` to return varying results, raise exceptions, or invoke functions when called; `spec` and `autospec` to constrain the API to a real object; and `wraps` to wrap an object or function. These capabilities change how the object behaves, so read the documentation of the exact API instead of relying solely on the name `Mock`.

## How Jest names mock functions and spies

In Jest, `jest.fn()` creates a mock function that can be configured with `mockReturnValue()` or `mockImplementation()` while also recording call information:

```javascript
const lookupMember = jest.fn();
lookupMember.mockReturnValue({ id: "customer-42", points: 120 });

const member = lookupMember("customer-42");

expect(member.points).toBe(120);
expect(lookupMember).toHaveBeenCalledWith("customer-42");
expect(lookupMember).toHaveBeenCalledTimes(1);
```

Jest calls this a mock function. In this scenario, the function is configured to return predefined data and also records calls. By test role, it performs both response stubbing and interaction tracking.

`jest.spyOn(object, methodName)` creates a spy on an object's method. By default, the spy still calls the original implementation; behavior can be replaced with `mockImplementation()` or `mockReturnValue()`. After testing, use `mockRestore()` or an appropriate cleanup mechanism to restore the method if needed.

```javascript
const notifier = {
  send(message) {
    return `sent: ${message}`;
  }
};

const sendSpy = jest.spyOn(notifier, "send");
const result = notifier.send("Order confirmed");

expect(result).toBe("sent: Order confirmed");
expect(sendSpy).toHaveBeenCalledWith("Order confirmed");

sendSpy.mockRestore();
```

The example shows Jest's spy still invokes the original method when the implementation has not been replaced. This is Jest-specific behavior; do not assume every library's spy behaves identically.

## Comparing terminology across tools

| Concept or purpose | Mockito (Java) | Python `unittest.mock` | Jest (JavaScript) |
|---|---|---|---|
| Create substitute object/function | `mock(Class)` | `Mock()` or `MagicMock()` | `jest.fn()` or `jest.mock()` |
| Configure return value | `when(...).thenReturn(...)` | `.return_value = ...` | `.mockReturnValue(...)` |
| Configure custom behavior | `thenAnswer(...)` or `doAnswer(...)` | `.side_effect = ...` | `.mockImplementation(...)` |
| Verify calls | `verify(...)` | `assert_called...` | `toHaveBeenCalled...` |
| Track real method | `spy(realObject)` | Can use `wraps` or suitable config | `jest.spyOn(object, method)` |
| Fake with simple implementation | Usually hand-written fake class | Usually hand-written fake class | Usually hand-written fake class |

The table lists representative APIs, not an exact one-to-one mapping between terms. Object creation, substitution scope, default behavior, restoration mechanisms, and verification methods also depend on version and configuration. Read the official documentation of the library in use before relying on a specific detail.

## One object can play multiple roles

The roles dummy, stub, fake, spy, and mock describe how an object is used in a test. They are not always technically separate classes.

For example, a Python `Mock` can:

- Return a sample customer when called — stub role.
- Record call counts and arguments — spy role in the sense of recording calls.
- Allow asserting it was called with a specific customer ID — interaction verification role.

That does not mean the object needs renaming into three different types. When describing a test, state the purpose clearly: “a test double supplying predefined customer data and recording lookup calls”. That phrasing is more accurate than arguing purely from API names.

A fake repository can also record operations if that is part of its implementation. However, if a test starts asserting too many internal recording details inside the fake, examine whether those assertions truly belong to the behavior of the component under test.

## Choosing test doubles by purpose, not by name

Before creating a test double, identify the problem to solve:

| Question | Usually suitable choice |
|---|---|
| Only need an unused placeholder parameter? | Dummy or simple value |
| Need the dependency to return a deterministic response? | Stub or mock API configured to return data |
| Need a simple stateful working implementation? | Hand-written fake, such as an in-memory repository |
| Need to know whether a call occurred and with which arguments? | Spy or mock with recording and verification |
| Need to protect a mandatory interaction at a boundary? | Mock or spy per library capabilities |
| Need to verify integration with a real system? | Integration test, not relying solely on test doubles |

Prefer testing meaningful outcomes and state. Verify interactions when that interaction is part of the contract, such as not sending payment twice or emitting an event after an order is confirmed. Avoid mocking every dependency and verifying every internal call, as that makes tests brittle on refactoring.

## Reading library documentation before use

When adopting a new framework or version, check these aspects:

1. **API definition:** which function or class creates the object? Does the object replace all methods or only record calls?
2. **Default behavior:** what do unconfigured calls return? Is the original method executed?
3. **Response configuration:** how are return values, callbacks, side effects, or exceptions configured?
4. **Verification:** how are call counts, call order, and arguments checked?
5. **Restoration and cleanup:** does the spy or mock mutate shared objects? When is restore/reset needed?
6. **Limitations:** can static methods, final classes, modules, or asynchronous objects be substituted? What plugins or config are required?
7. **Version:** have behavior and syntax changed between versions the project uses?

Do not rely on a tutorial for another version if the project uses a newer one. Nor should you conclude a library “does not support spies” merely because its API lacks a class named `Spy`; call-recording capability may be provided differently.

## Common confusions

- **Equating API names with conceptual roles:** Mockito's `mock()` can be configured to serve as a stub. Describe both the API and the usage purpose.
- **Assuming spies always call real methods:** default behavior depends on the library and configuration. Check documentation and examples for the exact framework.
- **Assuming stubs and mocks are always two separate classes:** one object can both supply responses and record interactions.
- **Calling fakes fake data:** a fake test double is a simple working implementation; sample data is test input. The two concepts differ.
- **Using mocks to check every detail:** verifying non-contractual internals makes tests fragile and hinders refactoring.
- **Forgetting to restore spies:** overridden methods can affect other tests if objects or state are shared.
- **Believing fakes replace integration tests:** fakes do not verify queries, protocols, or configuration of real systems.
- **Applying one library's syntax to another:** `when(...).thenReturn(...)`, `.return_value`, and `.mockReturnValue(...)` serve similar purposes but do not share syntax or all secondary behaviors.

## Checklist before using a test double

- [ ] Identified which dependency needs replacing and why.
- [ ] Identified whether the object needs to supply data, provide a simple implementation, or record/verify interactions.
- [ ] Distinguished the testing role from the library's specific API name.
- [ ] Checked default behavior of mocks or spies in the version in use.
- [ ] Verified only interactions belonging to the contract needing protection.
- [ ] Have a restore or cleanup mechanism if the test double mutates shared state.
- [ ] Not using fakes to replace integration testing against real systems.
- [ ] Tests stay focused on observable behavior and can be refactored safely.

## Conclusion

Dummy, stub, fake, spy, and mock are conceptual roles describing how test doubles are used in testing. API names in Mockito, Python `unittest.mock`, and Jest do not map one-to-one to those roles; the same object can both return predefined data and record interactions. Define the testing purpose first, read the behavior of the exact library and version, and then choose the appropriate API. This approach isolates dependencies at the right level, keeps assertions meaningful, and supports refactoring without locking tests to implementation details.
