# Tập hợp không sửa đổi được, khung nhìn không cho sửa và iterator tương ứng

Trong chương **Sử dụng Iterator với Java Collections Framework** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta tìm hiểu cách iterator hoạt động khi collection không cho phép sửa đổi. Java cung cấp các collection không sửa đổi được và các wrapper tạo khung nhìn chỉ đọc. Chúng vẫn cho phép đọc phần tử, nhưng những thao tác thay đổi như `add`, `remove`, `set` hoặc `Iterator.remove()` có thể bị từ chối bằng `UnsupportedOperationException`.

Điều quan trọng là phân biệt một collection không sửa đổi được với một khung nhìn không cho sửa. Một khung nhìn có thể vẫn phản ánh thay đổi được thực hiện trên collection nền thông qua một tham chiếu khác. Vì vậy, việc iterator không cho phép xóa phần tử không có nghĩa dữ liệu nền chắc chắn bất biến.

## 1. Các cách tạo collection không cho sửa

Java có một số cách thường dùng để tạo danh sách không cho phép thay đổi:

| Cách tạo | Đặc điểm | Phiên bản Java |
|---|---|---|
| `List.of(...)`, `Set.of(...)`, `Map.of(...)` | Tạo collection không sửa đổi được từ các phần tử truyền vào. | Java 9+ |
| `List.copyOf(source)` và các phương thức `copyOf` tương ứng | Tạo collection không sửa đổi được chứa các phần tử từ nguồn tại thời điểm sao chép. | Java 10+ |
| `Collections.unmodifiableList(source)` và các wrapper tương ứng | Tạo khung nhìn không cho sửa trên collection được cung cấp. | Java 1.2+ |

Ví dụ với `List.of`:

```java
import java.util.List;

List<String> roles = List.of("Reader", "Editor", "Admin");

System.out.println(roles.get(0)); // Reader
System.out.println(roles.size()); // 3
```

Ta vẫn có thể đọc kích thước, lấy phần tử theo chỉ số và duyệt bằng iterator. Tuy nhiên, các thao tác sửa đổi collection như `roles.add("Guest")`, `roles.remove("Reader")` hoặc `roles.set(0, "Guest")` sẽ ném `UnsupportedOperationException`.

Các collection được tạo bằng `of` không chấp nhận phần tử `null`. Với `Set.of`, các phần tử trùng nhau cũng không hợp lệ và việc tạo set sẽ ném `IllegalArgumentException`. Hãy xem hợp đồng của factory method tương ứng khi chọn cách khởi tạo.

## 2. Khung nhìn không cho sửa với `Collections.unmodifiableList`

`Collections.unmodifiableList(source)` trả về một **khung nhìn (view)** không cho phép client sửa danh sách thông qua tham chiếu view. Những thao tác đọc được chuyển tiếp tới danh sách nền; các thao tác thay đổi thông qua view bị từ chối.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
backing.add("An");
backing.add("Bình");

List<String> view = Collections.unmodifiableList(backing);

System.out.println(view); // [An, Bình]
```

Lệnh `view.add("Chi")` hoặc `view.remove("An")` ném `UnsupportedOperationException`. Tuy nhiên, nếu một đoạn mã khác vẫn giữ tham chiếu `backing`, nó có thể thay đổi danh sách nền:

```java
backing.add("Chi");
System.out.println(view); // [An, Bình, Chi]
```

Khung nhìn phản ánh phần tử vừa được thêm vì nó đọc cùng danh sách nền. Nó không phải snapshot và cũng không khóa collection. Nếu cần tạo một bản sao không sửa đổi được, hãy cân nhắc `List.copyOf(backing)`.

## 3. Phân biệt view không cho sửa và bản sao không sửa đổi được

Hai cách tạo dưới đây có hành vi khác nhau khi nguồn thay đổi:

```java
List<String> backing = new ArrayList<>(List.of("An", "Bình"));

List<String> view = Collections.unmodifiableList(backing);
List<String> snapshot = List.copyOf(backing);

backing.add("Chi");

System.out.println(view);     // [An, Bình, Chi]
System.out.println(snapshot); // [An, Bình]
```

| Tiêu chí | `Collections.unmodifiableList(backing)` | `List.copyOf(backing)` |
|---|---|---|
| Kết quả | Khung nhìn không cho sửa trên danh sách nền | Collection không sửa đổi được mới |
| Thay đổi `backing` sau khi tạo | View phản ánh thay đổi | Snapshot giữ các phần tử đã sao chép tại thời điểm tạo |
| Sửa qua kết quả trả về | Bị từ chối | Bị từ chối |
| Quan hệ với collection gốc | Cùng quan sát dữ liệu nền | Không phụ thuộc các thay đổi cấu trúc về sau của nguồn |

`List.copyOf` là bản sao nông (shallow copy) về cấu trúc collection. Nó sao chép các tham chiếu phần tử, không sao chép sâu từng đối tượng. Nếu phần tử là đối tượng có thể thay đổi, client vẫn có thể thay đổi trạng thái của đối tượng đó thông qua tham chiếu phần tử, dù không thể thêm hoặc xóa phần tử khỏi danh sách.

Ví dụ:

```java
final class User {
    private String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    void rename(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }
}

User user = new User("An");
List<User> users = List.copyOf(List.of(user));

users.get(0).rename("An Nguyễn");
System.out.println(users.get(0).displayName()); // An Nguyễn
```

Collection không cho thay đổi cấu trúc, nhưng đối tượng `User` bên trong vẫn có thể thay đổi. Nếu yêu cầu nghiệp vụ cần dữ liệu bất biến sâu, các phần tử cũng phải được thiết kế bất biến hoặc được sao chép theo quy tắc phù hợp.

## 4. Iterator của collection không cho sửa

Iterator của một collection không sửa đổi được vẫn hỗ trợ các thao tác đọc:

- `hasNext()` cho biết còn phần tử tiếp theo hay không.
- `next()` trả về phần tử kế tiếp và tiến con trỏ.

Nhưng `remove()` là thao tác thay đổi collection. Với iterator của `List.of`, `List.copyOf` hoặc khung nhìn `Collections.unmodifiableList`, thao tác xóa không được hỗ trợ và sẽ ném `UnsupportedOperationException`.

```java
List<String> names = List.of("An", "Bình");
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.remove(); // UnsupportedOperationException
```

Lời gọi `next()` vẫn thành công vì đọc được phép. Ngoại lệ chỉ xuất hiện khi gọi thao tác thay đổi. Do đó, không nên hiểu `UnsupportedOperationException` là collection không thể được duyệt.

Với `ListIterator`, các thao tác `add`, `set` và `remove` cũng là thao tác thay đổi. Khi danh sách được tạo bằng factory không sửa đổi được hoặc được bọc bằng unmodifiable wrapper, các thao tác đó không được hỗ trợ. Các thao tác đọc như `previous`, `next`, `hasPrevious` và `hasNext` vẫn có thể dùng theo hợp đồng của iterator.

## 5. Không nhầm collection không cho sửa với collection kích thước cố định

Một số API tạo ra danh sách có kích thước cố định nhưng vẫn cho phép thay thế phần tử. Ví dụ kinh điển là `Arrays.asList`:

```java
import java.util.Arrays;
import java.util.List;

String[] values = {"An", "Bình"};
List<String> names = Arrays.asList(values);

names.set(0, "Chi");       // Được phép
// names.add("Dũng");      // UnsupportedOperationException
// names.remove("Bình");   // UnsupportedOperationException
```

Danh sách này có kích thước cố định và được hỗ trợ bởi mảng ban đầu. `set` được hỗ trợ, và thay đổi phần tử có thể phản ánh ngược vào mảng. `add` và `remove` không được hỗ trợ vì chúng làm thay đổi kích thước. Vì vậy, “không thể thêm/xóa” chưa đủ để kết luận một collection là unmodifiable; cần xem từng thao tác nào được hỗ trợ.

| Loại collection | `set` | `add` / `remove` | Ghi chú |
|---|---|---|---|
| `ArrayList` | Có | Có | Có thể thay đổi cấu trúc và phần tử. |
| `Arrays.asList(array)` | Có | Không | Kích thước cố định, liên kết với mảng. |
| `Collections.unmodifiableList(list)` | Không | Không | View không cho sửa trên danh sách nền. |
| `List.of(...)` / `List.copyOf(...)` | Không | Không | Collection không sửa đổi được. |

## 6. Duyệt khung nhìn trong khi collection nền thay đổi

Unmodifiable wrapper không ngăn một đoạn mã khác thay đổi collection nền. Vì thế, iterator của view có thể chịu cùng quy tắc duyệt của collection nền.

Ví dụ với `ArrayList`:

```java
List<String> backing = new ArrayList<>(List.of("An", "Bình"));
List<String> view = Collections.unmodifiableList(backing);

Iterator<String> iterator = view.iterator();
System.out.println(iterator.next()); // An

backing.add("Chi");

// Một thao tác duyệt tiếp theo có thể ném ConcurrentModificationException.
System.out.println(iterator.next());
```

Iterator fail-fast của `ArrayList` có thể phát hiện thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException`. Đây là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ. Không được dựa vào việc mọi lần sửa đều chắc chắn bị phát hiện.

Nếu cần một lượt duyệt ổn định trước thay đổi về cấu trúc, có thể tạo snapshot:

```java
List<String> snapshot = List.copyOf(backing);
Iterator<String> snapshotIterator = snapshot.iterator();
```

Snapshot không phản ánh phần tử được thêm hoặc xóa khỏi `backing` sau khi tạo. Tuy nhiên, snapshot là bản sao nông; đối tượng phần tử có thể thay đổi như đã giải thích ở trên.

## 7. Xóa phần tử khi đang duyệt

Với collection có thể sửa như `ArrayList`, nếu cần xóa phần tử trong lúc duyệt, hãy dùng `Iterator.remove()` khi iterator hỗ trợ thao tác này:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi]
```

Với iterator của unmodifiable collection hoặc unmodifiable view, cùng lời gọi `remove()` sẽ ném `UnsupportedOperationException`. Nếu cần lọc một collection không cho sửa, hãy tạo collection mới chứa các phần tử mong muốn:

```java
List<String> source = List.of("An", "Bình", "Chi");
List<String> filtered = source.stream()
    .filter(name -> !name.equals("Bình"))
    .toList();
```

`Stream.toList()` trả về danh sách không sửa đổi được từ Java 16+. Nếu cần danh sách kết quả có thể sửa, dùng `collect(Collectors.toCollection(ArrayList::new))` hoặc tạo `ArrayList` từ kết quả.

## 8. Kiểm thử hành vi của collection và iterator

Các kiểm thử JUnit 5 dưới đây phân biệt view không cho sửa với snapshot, đồng thời xác nhận iterator vẫn đọc được nhưng không hỗ trợ xóa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class UnmodifiableCollectionsTest {
    @Test
    void unmodifiableViewReflectsChangesMadeToBackingList() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> view = Collections.unmodifiableList(backing);

        backing.add("Chi");

        assertEquals(List.of("An", "Bình", "Chi"), view);
        assertThrows(UnsupportedOperationException.class,
            () -> view.add("Dũng"));
    }

    @Test
    void iteratorOfUnmodifiableViewCanReadButCannotRemove() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> view = Collections.unmodifiableList(backing);
        Iterator<String> iterator = view.iterator();

        assertEquals("An", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(List.of("An", "Bình"), backing);
    }

    @Test
    void copyOfDoesNotReflectLaterStructuralChangesToSource() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> snapshot = List.copyOf(backing);

        backing.add("Chi");

        assertEquals(List.of("An", "Bình"), snapshot);
        assertThrows(UnsupportedOperationException.class,
            () -> snapshot.add("Dũng"));
    }

    @Test
    void fixedSizeArraysAsListAllowsSetButNotAdd() {
        String[] values = {"An", "Bình"};
        List<String> names = java.util.Arrays.asList(values);

        names.set(0, "Chi");

        assertEquals("Chi", values[0]);
        assertThrows(UnsupportedOperationException.class,
            () -> names.add("Dũng"));
    }
}
```

Kiểm thử `unmodifiableViewReflectsChangesMadeToBackingList` cho thấy view không tạo bản sao. Kiểm thử `iteratorOfUnmodifiableViewCanReadButCannotRemove` xác nhận iterator đọc được phần tử nhưng từ chối thao tác xóa. Kiểm thử `copyOfDoesNotReflectLaterStructuralChangesToSource` xác nhận snapshot không nhận các thay đổi cấu trúc phát sinh sau thời điểm sao chép.

## 9. Những điểm cần nhớ khi dùng iterator với collection không cho sửa

- Kiểm tra hợp đồng của collection: không sửa đổi được, chỉ cố định kích thước hay chỉ là khung nhìn không cho sửa.
- `Collections.unmodifiableList(source)` tạo view trên nguồn; thay đổi qua tham chiếu `source` có thể được nhìn thấy từ view.
- `List.copyOf(source)` tạo collection không sửa đổi được mới, không phản ánh thay đổi cấu trúc về sau của nguồn.
- Iterator vẫn có thể thực hiện thao tác đọc; `remove()` có thể ném `UnsupportedOperationException`.
- `ListIterator.add`, `set` và `remove` cũng là thao tác sửa đổi và có thể không được hỗ trợ.
- Không nhầm unmodifiable wrapper với cơ chế đồng bộ hoặc snapshot.
- Nếu cần xóa hoặc biến đổi dữ liệu, hãy tạo bản sao có thể sửa hoặc dùng collection có thể sửa phù hợp.

## Ghi nhớ

Collection không sửa đổi được vẫn có thể được duyệt. Iterator của nó cung cấp thao tác đọc, còn thao tác thay đổi như `remove()` bị từ chối bằng `UnsupportedOperationException`. `Collections.unmodifiableList` tạo khung nhìn không cho sửa nhưng vẫn phản ánh thay đổi từ danh sách nền; `List.copyOf` tạo một collection không sửa đổi được mới với cấu trúc được sao chép tại thời điểm tạo. Cần phân biệt hai hành vi này và không xem unmodifiable view là snapshot hay cơ chế bảo vệ truy cập đồng thời.
