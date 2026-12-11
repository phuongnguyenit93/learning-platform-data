# Quản lý việc giải phóng tài nguyên khi một bước thất bại

Một quy trình nghiệp vụ có thể mở file, lấy connection từ pool, bắt đầu transaction, giữ lock hoặc đặt reservation trước khi thực hiện các bước tiếp theo. Nếu một bước giữa chừng thất bại, hệ thống phải xác định tài nguyên nào đang được sở hữu, tài nguyên nào cần giải phóng và thứ tự giải phóng ra sao. Nếu bỏ sót, connection có thể bị giữ mãi, lock không được nhả, file tạm còn sót hoặc reservation tiếp tục chiếm hàng dù đơn hàng đã bị từ chối.

**Giải phóng tài nguyên (resource cleanup)** là việc kết thúc đúng cách vòng đời của tài nguyên mà một thành phần đã nhận quyền sở hữu hoặc đang quản lý. Cleanup thường bao gồm đóng, nhả, hủy, rollback phần chưa commit hoặc xóa tài nguyên tạm. Nó phải được thực hiện khi công việc thành công, thất bại hoặc bị hủy, theo đúng hợp đồng vòng đời.

Trong thiết kế liên kết lỏng, trách nhiệm cleanup cần gắn với nơi sở hữu tài nguyên và được biểu đạt trong hợp đồng cộng tác. Thành phần điều phối không nên tự ý giải phóng tài nguyên riêng của một provider nếu provider là owner. Ngược lại, consumer đã nhận quyền sở hữu một handle hoặc lease phải biết cách kết thúc vòng đời của nó. Phân định rõ ownership, cleanup và xử lý lỗi giúp cô lập sự cố mà không để trạng thái hoặc tài nguyên rò rỉ sang bước tiếp theo.

## 1. Vì sao phải nghĩ đến cleanup ngay khi thiết kế luồng xử lý?

Xét một quy trình xuất báo cáo:

1. Mở file đích tạm.
2. Lấy dữ liệu từ database.
3. Ghi dữ liệu vào file.
4. Đổi tên file tạm thành file hoàn chỉnh.
5. Đóng file và giải phóng connection.

Nếu bước lấy dữ liệu hoặc ghi file thất bại, file tạm có thể còn lại. Nếu connection không được trả về pool, các request sau có thể thiếu connection. Nếu file được đổi tên trước khi dữ liệu ghi hoàn tất, consumer có thể đọc một báo cáo dở dang.

Các rủi ro thường gặp:

- **Rò rỉ tài nguyên:** connection, file handle, lock, subscription hoặc worker không được giải phóng.
- **Giữ tài nguyên quá lâu:** một bước thất bại nhưng lock hoặc reservation vẫn chiếm chỗ.
- **Giải phóng sai thứ tự:** đóng connection trước khi transaction rollback hoặc đóng stream khi tác vụ ghi vẫn chạy.
- **Giải phóng hai lần:** nhiều nhánh lỗi cùng gọi release, gây lỗi hoặc làm sai trạng thái.
- **Làm mất lỗi gốc:** lỗi cleanup ghi đè lỗi khiến quy trình thất bại ban đầu.
- **Tạo trạng thái nghiệp vụ không nhất quán:** tài nguyên kỹ thuật đã đóng nhưng hiệu ứng nghiệp vụ đã xảy ra và cần xử lý bù.
- **Ảnh hưởng thành phần khác:** tài nguyên bị rò rỉ trong một request làm các request khác chậm hoặc thất bại.

Cleanup không phải một đoạn xử lý phụ thêm vào cuối hàm. Nó là một phần của hợp đồng vòng đời và cần được thiết kế cùng với cách acquire, sử dụng, chuyển giao và xử lý lỗi.

## 2. Phân biệt tài nguyên kỹ thuật với hiệu ứng nghiệp vụ

Không phải mọi thứ cần “hoàn tác” đều là tài nguyên cùng một loại.

**Tài nguyên kỹ thuật** là thứ được cấp phát hoặc chiếm giữ trong lúc xử lý và cần kết thúc vòng đời: file handle, database connection, transaction chưa commit, lock, semaphore permit, stream, socket, temporary directory hoặc subscription.

**Hiệu ứng nghiệp vụ** là thay đổi có ý nghĩa trong miền nghiệp vụ: giữ hàng, tạo giao dịch thanh toán, gửi thông báo, xác nhận đơn hoặc ghi nhận một khoản phí. Khi bước sau thất bại, hiệu ứng này có thể cần một hành động bù (compensation), nhưng không phải lúc nào cũng có thể xóa bỏ như thể chưa từng xảy ra.

| Trường hợp | Loại | Cách xử lý thường gặp |
|---|---|---|
| File handle đã mở | Tài nguyên kỹ thuật | Đóng trong mọi đường thoát |
| Connection đã lấy từ pool | Tài nguyên kỹ thuật | Trả về pool hoặc dispose theo hợp đồng |
| Transaction chưa commit | Tài nguyên kỹ thuật và trạng thái giao dịch | Rollback nếu còn active |
| Lock đã acquire | Tài nguyên đồng bộ | Release đúng owner và đúng token |
| Reservation giữ hàng | Hiệu ứng nghiệp vụ có thời hạn | Gọi nghiệp vụ release/cancel theo hợp đồng |
| Thanh toán đã capture | Hiệu ứng nghiệp vụ | Có thể cần refund hoặc quy trình đối soát |
| Email đã gửi | Hiệu ứng bên ngoài | Không thể thu hồi; có thể gửi thông báo đính chính nếu cần |

Một thao tác rollback database trong transaction chưa commit có thể hủy các thay đổi chưa được công bố trong transaction đó. Nó không tự động hoàn tiền ở Payment hoặc thu hồi email đã gửi. Các hiệu ứng đã vượt qua ranh giới hệ thống thường cần compensation hoặc quy trình xử lý riêng.

Hãy đặt tên và hợp đồng chính xác. Gọi mọi hành động sau lỗi là cleanup có thể khiến nhóm bỏ qua khác biệt giữa đóng tài nguyên, rollback giao dịch và bù trừ nghiệp vụ.

## 3. Xác định ai sở hữu tài nguyên

Trước khi quyết định ai phải cleanup, cần xác định quyền sở hữu.

Một quy tắc thực tế:

- Thành phần tạo hoặc acquire tài nguyên thường chịu trách nhiệm giải phóng, trừ khi hợp đồng chuyển ownership cho bên khác.
- Thành phần chỉ mượn hoặc sử dụng tài nguyên không được tự ý dispose tài nguyên do caller sở hữu.
- Khi ownership được chuyển giao, bên nhận phải biết rõ thời điểm chuyển giao và trách nhiệm cleanup.
- Nếu một factory trả về handle, hợp đồng phải nói rõ ai đóng handle và khi nào.
- Nếu pool hoặc container quản lý vòng đời, consumer chỉ trả tài nguyên về pool hoặc dùng nó trong scope được cấp; không tự dispose pool dùng chung.

Ví dụ, repository nhận một connection từ pool:

~~~ts
interface DatabaseConnection {
  query(sql: string, params?: readonly unknown[]): Promise<unknown>;
  beginTransaction(): Promise<Transaction>;
  release(): Promise<void>;
}

interface Transaction {
  acquireLock(key: string): Promise<{ release(): Promise<void> }>;
  isActive(): boolean;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}

interface ConnectionPool {
  acquire(): Promise<DatabaseConnection>;
}

class OrderRepository {
  constructor(private readonly pool: ConnectionPool) {}

  async findOrder(orderId: string): Promise<unknown> {
    const connection = await this.pool.acquire();

    try {
      return await connection.query(
        "select * from orders where id = ?",
        [orderId]
      );
    } finally {
      await connection.release();
    }
  }
}
~~~

Trong ví dụ, repository acquire một connection cho thao tác và trả nó về pool trong finally. Nó không đóng toàn bộ pool vì pool thuộc vòng đời của ứng dụng hoặc composition root.

Nếu repository được truyền một connection đang nằm trong transaction do caller quản lý, quy tắc khác: repository mượn connection và không được release nó. Hợp đồng phải phân biệt connection do mình acquire với connection được truyền vào.

## 4. Bảo đảm cleanup bằng try/finally

Với một tài nguyên đơn lẻ, cấu trúc try/finally là cách trực tiếp để bảo đảm giải phóng dù phần sử dụng trả về bình thường hay ném lỗi.

~~~ts
async function readReport(
  pool: ConnectionPool,
  reportId: string
): Promise<Report> {
  const connection = await pool.acquire();

  try {
    return await loadReport(connection, reportId);
  } finally {
    await connection.release();
  }
}
~~~

Một số điểm quan trọng:

- Acquire nằm trước try vì nếu acquire thất bại thì chưa có tài nguyên để release.
- Toàn bộ phần sử dụng nằm trong try.
- Cleanup nằm trong finally nên vẫn chạy khi return hoặc throw.
- Cần await thao tác cleanup bất đồng bộ; nếu không, hàm có thể hoàn tất trước khi tài nguyên được giải phóng.
- finally không nên chứa logic nghiệp vụ không liên quan đến kết thúc vòng đời.

Không nên viết:

~~~ts
const connection = await pool.acquire();
const report = await loadReport(connection, reportId);
await connection.release();
return report;
~~~

Nếu loadReport ném lỗi, release không được gọi. Mẫu này chỉ an toàn nếu có một scope bên ngoài chắc chắn chịu trách nhiệm cleanup.

Cũng cần lưu ý rằng nếu release() ném lỗi trong finally, lỗi cleanup có thể thay thế lỗi ban đầu đang được truyền ra. Khi cleanup có thể thất bại, cần chính sách giữ lại cả lỗi gốc lẫn lỗi cleanup.

## 5. Giữ lại lỗi gốc khi cleanup cũng thất bại

Một quy trình có thể gặp lỗi trong công việc chính và sau đó gặp thêm lỗi khi giải phóng tài nguyên. Ví dụ, ghi file thất bại vì disk full, rồi close stream cũng báo lỗi. Nếu chỉ ném lỗi cuối cùng, nguyên nhân khiến công việc thất bại có thể bị che khuất.

Có thể gom hai lỗi bằng AggregateError:

~~~ts
async function withConnection<T>(
  pool: ConnectionPool,
  work: (connection: DatabaseConnection) => Promise<T>
): Promise<T> {
  const connection = await pool.acquire();

  let hasWorkError = false;
  let workError: unknown;

  try {
    return await work(connection);
  } catch (error) {
    hasWorkError = true;
    workError = error;
    throw error;
  } finally {
    try {
      await connection.release();
    } catch (cleanupError) {
      if (hasWorkError) {
        throw new AggregateError(
          [workError, cleanupError],
          "Work and connection cleanup both failed"
        );
      }

      throw cleanupError;
    }
  }
}
~~~

Khi công việc chính thành công nhưng release thất bại, caller nhận lỗi cleanup vì tài nguyên chưa được trả đúng cách. Khi cả hai cùng thất bại, AggregateError giữ lại cả hai nguyên nhân để log, phân loại và xử lý.

Tùy runtime, framework và chính sách lỗi của hệ thống, có thể dùng một kiểu lỗi riêng chứa primaryError và cleanupErrors thay cho AggregateError. Điều quan trọng là không âm thầm bỏ qua lỗi cleanup và cũng không làm mất lỗi gốc.

Không nên mặc định ghi log rồi nuốt mọi lỗi cleanup. Với một file tạm không xóa được, một lock không release được hoặc connection không trả về pool, hệ thống có thể cần cảnh báo, retry có giới hạn hoặc đưa tài nguyên vào trạng thái cần phục hồi.

## 6. Khi có nhiều tài nguyên, giải phóng theo thứ tự ngược

Nếu một quy trình acquire nhiều tài nguyên, thứ tự cleanup thường là ngược với thứ tự acquire. Tài nguyên được lấy sau có thể phụ thuộc vào tài nguyên lấy trước.

Ví dụ:

1. Acquire connection.
2. Bắt đầu transaction trên connection.
3. Acquire advisory lock trong transaction.
4. Thực hiện cập nhật.

Khi kết thúc, cần nhả lock hoặc kết thúc transaction trước khi release connection. Mẫu tổng quát là **LIFO (last in, first out)**:

~~~text
Acquire A
  Acquire B
    Acquire C
      Work
    Release C
  Release B
Release A
~~~

Ví dụ với nested try/finally:

~~~ts
const connection = await pool.acquire();

try {
  const transaction = await connection.beginTransaction();

  try {
    const lock = await transaction.acquireLock(orderId);

    try {
      await updateOrder(transaction, orderId);
      await transaction.commit();
    } finally {
      await lock.release();
    }
  } catch (error) {
    await rollbackIfActive(transaction);
    throw error;
  }
} finally {
  await connection.release();
}
~~~

Ví dụ cần điều chỉnh theo hợp đồng cụ thể của database driver: một số lock tự được giải phóng khi transaction kết thúc, một số lock có vòng đời khác. Không được release thủ công nếu provider quy định tài nguyên đã được transaction quản lý hoặc đã tự giải phóng.

Nếu commit đã thành công nhưng release một lock độc lập báo lỗi, không được kết luận transaction đã rollback hoặc tự động chạy lại toàn bộ nghiệp vụ. Cần ghi nhận lỗi cleanup riêng, xác minh trạng thái commit theo khả năng của provider và xử lý lock bằng đúng ownership token. Hợp đồng lock nên nói rõ lock được giải phóng bởi transaction hay bởi caller.

Với nhiều tài nguyên độc lập, có thể cleanup theo thứ tự phụ thuộc ngược thay vì chỉ theo thứ tự tạo. Hãy vẽ quan hệ sở hữu và phụ thuộc để tránh đóng một tài nguyên khi tài nguyên khác vẫn đang sử dụng nó.

## 7. Xử lý lỗi trong lúc acquire nhiều tài nguyên

Một lỗi dễ bị bỏ sót xảy ra khi acquire tài nguyên thứ hai thất bại sau khi tài nguyên thứ nhất đã được lấy thành công.

Ví dụ:

~~~ts
const file = await openTemporaryFile();
const connection = await pool.acquire();

try {
  await writeReport(file, connection);
} finally {
  await connection.release();
  await file.close();
}
~~~

Nếu pool.acquire() thất bại, chương trình chưa vào try, vì vậy file không được đóng. Tài nguyên đầu tiên bị rò rỉ.

Có thể lồng scope ngay sau mỗi lần acquire thành công:

~~~ts
const file = await openTemporaryFile();

try {
  const connection = await pool.acquire();

  try {
    await writeReport(file, connection);
  } finally {
    await connection.release();
  }
} finally {
  await file.close();
}
~~~

Ngay khi một tài nguyên được acquire, hãy đăng ký cleanup của nó trước khi thực hiện thao tác có thể thất bại tiếp theo. Với số lượng tài nguyên lớn, một resource scope hoặc stack cleanup có thể giúp giảm lồng nhau, nhưng phải bảo đảm:
- Cleanup được đăng ký ngay sau khi acquire thành công.
- Cleanup chạy theo thứ tự ngược.
- Một cleanup lỗi không ngăn các cleanup còn lại được thử.
- Scope chỉ dispose một lần hoặc có hành vi idempotent rõ.
- Lỗi chính và lỗi cleanup được giữ lại cùng nhau.

## 8. Resource scope và nguyên tắc đăng ký cleanup sớm

Một resource scope có thể quản lý nhiều hàm cleanup và thực hiện chúng khi scope kết thúc.

~~~ts
type Cleanup = () => void | Promise<void>;

class AsyncResourceScope {
  private cleanups: Cleanup[] = [];
  private disposed = false;

  defer(cleanup: Cleanup): void {
    if (this.disposed) {
      throw new Error("Resource scope is already disposed");
    }

    this.cleanups.push(cleanup);
  }

  async dispose(): Promise<void> {
    if (this.disposed) {
      return;
    }

    this.disposed = true;
    const errors: unknown[] = [];

    for (const cleanup of this.cleanups.reverse()) {
      try {
        await cleanup();
      } catch (error) {
        errors.push(error);
      }
    }

    if (errors.length > 0) {
      throw new AggregateError(errors, "One or more cleanups failed");
    }
  }
}
~~~

Cách dùng:

~~~ts
const scope = new AsyncResourceScope();

try {
  const file = await openTemporaryFile();
  scope.defer(() => file.close());

  const connection = await pool.acquire();
  scope.defer(() => connection.release());

  await writeReport(file, connection);
} finally {
  await scope.dispose();
}
~~~

Scope giải phóng connection trước file vì connection được đăng ký sau. Nếu acquire connection thất bại, file đã được đăng ký nên vẫn được đóng.

Đây là ví dụ tối giản với scope một lần dispose. Nếu thân công việc đã thất bại và dispose cũng thất bại, lỗi từ finally có thể thay thế lỗi gốc. Một implementation dùng trong production nên kết hợp lỗi của thân công việc với danh sách lỗi cleanup, tương tự mẫu AggregateError ở phần trước. Cũng cần xác định rõ hành vi khi cleanup được gọi lặp, khi nhiều caller dispose đồng thời và cách log hoặc phục hồi cleanup thất bại.

## 9. Transaction: commit, rollback và đóng connection là ba việc khác nhau

Database transaction có vòng đời riêng. Cần phân biệt:

- **Commit:** xác nhận các thay đổi của transaction thành kết quả được lưu theo cam kết của database.
- **Rollback:** hủy các thay đổi chưa commit trong transaction còn active.
- **Release/close connection:** trả connection về pool hoặc kết thúc kết nối theo quyền sở hữu.

Một lỗi trong bước cập nhật thường cần rollback trước khi connection được release. Nhưng nếu commit đã thành công, không thể rollback kết quả đã commit chỉ bằng cách gọi rollback lần nữa.

Ví dụ:

~~~ts
async function transfer(
  pool: ConnectionPool,
  fromId: string,
  toId: string,
  amountMinor: number
): Promise<void> {
  const connection = await pool.acquire();
  let transaction: Transaction | undefined;

  try {
    transaction = await connection.beginTransaction();

    await debit(transaction, fromId, amountMinor);
    await credit(transaction, toId, amountMinor);

    await transaction.commit();
  } catch (error) {
    if (transaction?.isActive()) {
      await transaction.rollback();
    }

    throw error;
  } finally {
    await connection.release();
  }
}
~~~

Đoạn minh họa giả định driver cung cấp isActive() và rollback() an toàn khi transaction còn hoạt động. API thực tế có thể dùng trạng thái hoặc quy tắc khác. Nếu rollback thất bại, cần giữ cả lỗi thao tác và lỗi rollback; không để lỗi rollback làm mất thông tin ban đầu.

Nếu kết quả commit không xác định do mất kết nối ngay sau khi gửi lệnh, không nên giả định transaction chắc chắn rollback. Có thể database đã commit nhưng phản hồi không đến được ứng dụng. Cần cơ chế tra cứu trạng thái, idempotency hoặc đối soát theo khả năng của hệ thống.

## 10. Cleanup không đồng nghĩa với compensation trong quy trình phân tán

Trong một quy trình nhiều dịch vụ, một bước có thể đã hoàn tất hiệu ứng nghiệp vụ trước khi bước tiếp theo thất bại.

Ví dụ:
1. Inventory giữ hàng.
2. Payment capture tiền.
3. Order ghi nhận xác nhận nhưng database của Order gặp sự cố.

Đóng HTTP client hoặc database connection chỉ giải phóng tài nguyên kỹ thuật. Nó không tự động trả lại tiền hoặc giải phóng reservation. Các hiệu ứng nghiệp vụ đã hoàn tất cần hành động bù theo quy trình.

| Tình huống | Cleanup kỹ thuật | Compensation nghiệp vụ |
|---|---|---|
| Request thất bại khi gọi Inventory | Đóng response stream, trả connection | Nếu không rõ Inventory đã giữ hàng chưa, tra cứu trạng thái trước khi hành động |
| Payment đã capture, bước Order thất bại | Đóng client/connection | Gửi yêu cầu refund hoặc đưa vào quy trình đối soát |
| Reservation đã tạo nhưng thanh toán bị từ chối | Giải phóng connection dùng để gọi service | Gọi Inventory cancel/release reservation |
| Ghi file tạm thất bại | Đóng file handle | Xóa file tạm nếu owner cho phép |
| Transaction chưa commit bị lỗi | Rollback transaction, release connection | Thường không cần compensation bên ngoài cho phần chưa commit |

Với quy trình phân tán, compensation có thể thất bại hoặc chỉ có ý nghĩa gần đúng, không nhất thiết khôi phục thế giới về trạng thái ban đầu. Hãy dùng workflow hoặc Saga để lưu trạng thái, retry hành động bù và đưa trường hợp không thể tự động phục hồi vào hàng đợi xử lý.

Không nên đặt logic refund hoặc release reservation vào một finally chung như thể nó là thao tác đóng file. Cleanup phải nhanh, có phạm vi tài nguyên rõ và có ngữ nghĩa vòng đời; compensation là hành động nghiệp vụ có thể cần trạng thái, quyền hạn, idempotency và theo dõi riêng.

## 11. Cleanup phải an toàn khi gọi lặp

Một số tình huống có thể khiến cleanup được yêu cầu nhiều lần:
- finally chạy sau khi một nhánh đã chủ động release.
- Timeout và cancellation cùng kích hoạt.
- Worker phục hồi sau khi lease đã hết hạn.
- Consumer retry một command release vì không nhận được phản hồi.
- Một handler xử lý cả lỗi và tín hiệu shutdown.

Nếu release không idempotent, lần gọi thứ hai có thể ném lỗi hoặc giải phóng nhầm tài nguyên mới được cấp cho chủ thể khác.

Một handle có thể bảo vệ trạng thái đã release:

~~~ts
class FileHandleOwner {
  private closed = false;

  constructor(private readonly file: FileHandle) {}

  async close(): Promise<void> {
    if (this.closed) {
      return;
    }

    this.closed = true;
    await this.file.close();
  }
}
~~~

Đoạn mã này minh họa chính sách close một lần trong cùng tiến trình: sau khi bắt đầu close, wrapper không thử đóng lại nếu lời gọi đầu tiên báo lỗi. Điều đó tránh gọi lặp ngoài ý muốn, nhưng không tự phục hồi được một close thất bại; hệ thống cần ghi nhận trạng thái và có chính sách riêng nếu provider cho phép thử lại an toàn. Trong hệ thống phân tán, cờ trong bộ nhớ không đủ để bảo đảm idempotency. Provider cần nhận một định danh thao tác hoặc token sở hữu và ghi nhận trạng thái release một cách bền vững.

Với lock hoặc lease, chỉ dùng resource ID có thể chưa đủ. Nếu lock đã hết hạn và được cấp lại cho owner khác, một release đến trễ từ owner cũ không được phép nhả lock của owner mới. Có thể cần fencing token, lease version hoặc ownership token để provider xác minh bên gọi vẫn có quyền giải phóng.

## 12. Cancellation và timeout: không giải phóng khi công việc vẫn đang sử dụng

Khi caller timeout hoặc gửi cancellation, thao tác bên dưới có thể chưa dừng. Nếu cleanup giải phóng connection hoặc file ngay trong khi một tác vụ nền vẫn đang dùng nó, có thể xảy ra lỗi dữ liệu hoặc race condition.

Ví dụ, Promise.all có thể reject ngay khi một promise đầu tiên thất bại, trong khi các promise còn lại vẫn tiếp tục chạy. Nếu caller lập tức release tài nguyên dùng chung, các tác vụ còn lại có thể tiếp tục truy cập tài nguyên đã đóng.

Một cách chờ tất cả tác vụ kết thúc trước khi cleanup là Promise.allSettled:

~~~ts
const tasks = [
  writeSectionA(file),
  writeSectionB(file),
  writeSectionC(file)
];

const results = await Promise.allSettled(tasks);

const failures = results
  .filter((result): result is PromiseRejectedResult =>
    result.status === "rejected"
  );

if (failures.length > 0) {
  throw new AggregateError(
    failures.map(item => item.reason),
    "One or more report sections failed"
  );
}
~~~

Nếu các tác vụ có thể hủy, hãy gửi tín hiệu cancellation, sau đó chờ chúng dừng hoặc đạt trạng thái an toàn trước khi giải phóng tài nguyên dùng chung. Không phải thư viện nào cũng tôn trọng AbortSignal; hợp đồng cần nêu rõ.

Đối với timeout:
- Timeout của caller không đồng nghĩa provider đã dừng.
- Cần phân biệt dừng chờ với hủy công việc.
- Không release tài nguyên dùng chung cho đến khi mọi consumer của tài nguyên đã kết thúc.
- Nếu không thể xác định tác vụ đã dừng, có thể cần quarantine resource hoặc đóng scope theo chính sách phục hồi riêng.

## 13. Giải phóng lock, semaphore và lease

Lock và semaphore là tài nguyên đồng bộ, thường ảnh hưởng đến các worker khác. Nếu một bước lỗi mà không release, các worker có thể bị chặn cho đến khi timeout hoặc lease hết hạn.

Mẫu cơ bản:

~~~ts
const lock = await lockManager.acquire(orderId);

try {
  await updateOrderState(orderId);
} finally {
  await lock.release();
}
~~~

Hợp đồng lock cần làm rõ:
- Lock có owner hoặc token duy nhất không?
- Release có idempotent không?
- Lock có tự hết hạn hay không?
- Nếu owner chết, cơ chế phục hồi là gì?
- Có fencing token để ngăn owner cũ tiếp tục ghi không?
- Thao tác release có thể timeout hoặc thất bại không?

Nếu lock là lease có thời hạn, việc release sau khi lease hết hạn phải được xác thực bằng token. Một worker cũ không được phép release lease mới của worker khác.

Với semaphore permit, cần bảo đảm mỗi lần acquire thành công có đúng một lần release. Nếu có nhiều nhánh return hoặc throw, try/finally là cách giữ cân bằng acquire/release.

## 14. Tài nguyên tạm và dữ liệu dở dang

File tạm, thư mục làm việc, object lưu trữ tạm và message staging có thể còn lại sau lỗi. Việc xóa ngay trong finally có thể không thành công do quyền truy cập, lỗi filesystem hoặc tiến trình bị kill đột ngột.

Một thiết kế bền hơn có thể kết hợp:
- Tạo tên tạm duy nhất theo request hoặc job ID.
- Ghi nội dung hoàn chỉnh vào vị trí tạm.
- Flush hoặc xác nhận dữ liệu theo cam kết cần thiết.
- Chỉ publish/rename sau khi hoàn tất.
- Xóa tệp tạm trong cleanup bình thường.
- Có job quét dọn các tài nguyên tạm quá hạn khi tiến trình chết trước finally.

Không nên xóa dữ liệu mà owner khác đang sử dụng. Quyền sở hữu và thời hạn của tài nguyên tạm cần được biểu đạt rõ. Với object storage, có thể dùng prefix hoặc metadata chứa owner, createdAt và expiry để job dọn dẹp xác định chính xác tài nguyên an toàn để xóa.

## 15. Dependency injection giúp kiểm soát và kiểm thử cleanup

Nếu một lớp tự tạo connection, lock manager hoặc file system client bên trong, việc thay implementation để kiểm thử các nhánh lỗi sẽ khó hơn. Tiêm các factory hoặc port cho phép kiểm soát thời điểm acquire và hành vi release.

Ví dụ:

~~~ts
interface LockHandle {
  release(): Promise<void>;
}

interface LockProvider {
  acquire(key: string): Promise<LockHandle>;
}

class OrderUpdater {
  constructor(
    private readonly locks: LockProvider,
    private readonly repository: OrderRepository
  ) {}

  async update(orderId: string): Promise<void> {
    const lock = await this.locks.acquire(orderId);

    try {
      await this.repository.update(orderId);
    } finally {
      await lock.release();
    }
  }
}
~~~

Trong kiểm thử, có thể truyền fake LockProvider để:
- Acquire thành công rồi repository ném lỗi.
- Release cũng ném lỗi.
- Acquire thất bại trước khi có handle.
- Release được gọi đúng một lần.
- Hai request cạnh tranh cùng một key.
- Lock handle thuộc owner khác bị từ chối release.

Dependency injection làm rõ ai tạo và ai sử dụng dependency. Port của LockProvider mô tả năng lực cần thiết; implementation cụ thể có thể dùng database lock, distributed lock hoặc cơ chế khác. Consumer không cần phụ thuộc vào thư viện lock.

Hợp đồng cần nói rõ LockHandle được sở hữu bởi caller sau khi acquire thành công và caller phải release. Nếu provider tự quản lý vòng đời, không được yêu cầu consumer release thêm.

## 16. Kiểm thử các đường thất bại, không chỉ đường thành công

Một test chỉ kiểm tra tác vụ thành công không chứng minh cleanup đúng. Cần kiểm tra từng điểm có thể thất bại sau khi tài nguyên đã được acquire.

Ma trận kiểm thử có thể gồm:

| Điểm thất bại | Điều cần xác nhận |
|---|---|
| Acquire tài nguyên đầu tiên thất bại | Không gọi cleanup cho tài nguyên chưa được cấp |
| Acquire tài nguyên thứ hai thất bại | Tài nguyên đầu tiên đã cấp được giải phóng |
| Bước sử dụng đầu tiên thất bại | Tất cả tài nguyên đã acquire được cleanup |
| Bước cuối thất bại | Cleanup vẫn chạy theo thứ tự đúng |
| Cleanup đầu tiên thất bại | Các cleanup còn lại vẫn được thử |
| Công việc và cleanup cùng thất bại | Lỗi gốc và lỗi cleanup đều được giữ |
| Cancellation xảy ra | Tác vụ đang dùng resource dừng hoặc được chờ trước cleanup |
| Release được gọi lặp | Không giải phóng nhầm hoặc gây tác dụng phụ |
| Tiến trình bị dừng đột ngột | Có cơ chế lease expiry hoặc job dọn dẹp phục hồi |

Ví dụ kiểm thử thứ tự release:

~~~ts
it("releases resources in reverse acquisition order", async () => {
  const calls: string[] = [];

  const first = {
    async close() {
      calls.push("close-first");
    }
  };

  const second = {
    async release() {
      calls.push("release-second");
    }
  };

  const run = async () => {
    try {
      calls.push("acquire-first");
      calls.push("acquire-second");
      throw new Error("work failed");
    } finally {
      await second.release();
      await first.close();
    }
  };

  await expect(run()).rejects.toThrow("work failed");
  expect(calls).toEqual([
    "acquire-first",
    "acquire-second",
    "release-second",
    "close-first"
  ]);
});
~~~

Trong test thực tế, hãy kiểm tra cả exception được trả ra và trạng thái của fake resource, không chỉ danh sách lời gọi. Với cleanup lỗi, xác nhận lỗi gốc vẫn có thể được truy xuất.

## 17. Quan sát và vận hành khi cleanup thất bại

Một số lỗi cleanup không thể giải quyết ngay trong request. Cần có cách phát hiện và phục hồi.

Thông tin hữu ích để log hoặc phát metric:
- Resource type và định danh không nhạy cảm.
- Owner hoặc request/job correlation ID.
- Thời điểm acquire và thời lượng giữ.
- Kết quả cleanup và số lần thử.
- Lỗi công việc chính và lỗi cleanup riêng.
- Trạng thái transaction, lease hoặc reservation.
- Tuổi của tài nguyên tạm chưa được dọn.

Tránh log credential, connection string, token hoặc nội dung nhạy cảm. Định danh dùng trong log phải đủ để truy vết mà không làm lộ bí mật.

Các biện pháp vận hành có thể gồm:
- Metric số connection đang mượn và thời gian giữ.
- Cảnh báo lock/lease tồn tại quá lâu.
- Theo dõi số file tạm quá hạn.
- Pool health check và loại bỏ connection không còn an toàn.
- Retry cleanup có giới hạn khi thao tác idempotent.
- Reconciliation job cho reservation hoặc trạng thái phân tán chưa xác định.
- Runbook cho trường hợp tài nguyên không thể tự giải phóng.

Không nên retry vô hạn một thao tác cleanup không idempotent. Cần giới hạn số lần thử, backoff và một trạng thái cuối để con người hoặc tiến trình phục hồi có thể xử lý.

## 18. Quy trình thiết kế cleanup cho một bước có thể thất bại

Khi thiết kế một quy trình nhiều bước, hãy thực hiện:

1. **Liệt kê tài nguyên:** connection, transaction, lock, file, stream, subscription, reservation và các handle được acquire.
2. **Xác định owner:** ai tạo, ai mượn, ai có quyền dispose và ownership có chuyển giao không.
3. **Đánh dấu điểm acquire:** sau mỗi lần acquire thành công, đăng ký ngay hành động cleanup tương ứng.
4. **Xác định thứ tự:** giải phóng theo dependency ngược hoặc thứ tự LIFO khi phù hợp.
5. **Phân loại lỗi:** lỗi nghiệp vụ, lỗi hạ tầng, timeout, cancellation và kết quả chưa xác định.
6. **Bảo toàn lỗi:** giữ cả lỗi công việc và lỗi cleanup; không nuốt lỗi quan trọng.
7. **Phân biệt compensation:** xác định hiệu ứng nghiệp vụ đã hoàn tất nào cần hành động bù hoặc đối soát.
8. **Thiết kế tính lặp:** quy định release idempotency, owner token và hành vi khi cleanup được gọi nhiều lần.
9. **Xử lý tác vụ đồng thời:** hủy hoặc chờ các công việc còn dùng resource trước khi dispose.
10. **Kiểm thử failure path:** làm hỏng từng bước sau acquire và xác nhận mọi tài nguyên được xử lý.
11. **Thiết kế phục hồi:** thêm lease expiry, scavenger hoặc reconciliation cho trường hợp tiến trình chết trước cleanup.
12. **Theo dõi production:** log, metric và alert cho tài nguyên tồn tại quá lâu hoặc cleanup thất bại.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ release ở đường thành công | Tài nguyên rò rỉ khi exception | Dùng try/finally hoặc resource scope |
| Acquire nhiều tài nguyên trước khi vào try | Acquire sau thất bại làm rò tài nguyên trước | Đăng ký cleanup ngay sau mỗi acquire |
| Release theo thứ tự tạo | Tài nguyên phụ thuộc có thể bị đóng quá sớm | Cleanup theo thứ tự ngược |
| Cleanup lỗi ghi đè lỗi gốc | Mất nguyên nhân thất bại ban đầu | Giữ cả hai bằng AggregateError hoặc kiểu lỗi riêng |
| Nuốt mọi lỗi cleanup | Không phát hiện rò rỉ hoặc trạng thái nguy hiểm | Phân loại, log, metric và phục hồi có giới hạn |
| Release tài nguyên mượn từ caller | Caller mất tài nguyên vẫn cần dùng | Làm rõ borrowed vs owned trong hợp đồng |
| Gọi release nhiều lần không kiểm soát | Giải phóng nhầm hoặc tạo lỗi phụ | Idempotent handle và ownership token |
| Xem rollback là hoàn tác mọi dịch vụ | Hiệu ứng bên ngoài vẫn tồn tại | Dùng compensation/Saga cho hiệu ứng nghiệp vụ |
| Cleanup trong khi task khác còn sử dụng | Race condition và lỗi I/O | Hủy và chờ task kết thúc hoặc đạt trạng thái an toàn |
| Chỉ kiểm thử happy path | Không phát hiện lỗi ở acquire, release hoặc cleanup | Failure injection cho từng bước |
| Chỉ dựa vào finally khi process bị kill | Cleanup không chạy khi tiến trình chết đột ngột | Lease, expiry và cơ chế phục hồi ngoài tiến trình |

## 20. Checklist review

Trước khi chấp nhận một quy trình có nhiều tài nguyên, hãy hỏi:

- [ ] Từng tài nguyên đã có owner và quy tắc vòng đời rõ chưa?
- [ ] Consumer biết nó sở hữu hay chỉ mượn handle không?
- [ ] Mỗi acquire thành công có cleanup được đăng ký ngay không?
- [ ] Cleanup có chạy khi return, throw, timeout và cancellation không?
- [ ] Nhiều tài nguyên được giải phóng theo thứ tự an toàn không?
- [ ] Một cleanup thất bại có ngăn các cleanup còn lại chạy không?
- [ ] Lỗi cleanup có làm mất lỗi công việc ban đầu không?
- [ ] Release có an toàn khi được gọi lặp không?
- [ ] Transaction chưa commit, transaction đã commit và kết quả commit chưa xác định được phân biệt không?
- [ ] Hiệu ứng nghiệp vụ đã hoàn tất có cần compensation hoặc reconciliation không?
- [ ] Tác vụ đồng thời đã dừng trước khi tài nguyên dùng chung bị dispose chưa?
- [ ] Có lease expiry hoặc job phục hồi khi process chết đột ngột không?
- [ ] Có kiểm thử từng failure point và quan sát cleanup trong production không?

## Kết luận

Quản lý cleanup khi một bước thất bại bắt đầu từ việc xác định ownership, vòng đời và hợp đồng release của từng tài nguyên. Đăng ký cleanup ngay sau khi acquire, dùng try/finally hoặc resource scope và giải phóng theo thứ tự ngược giúp xử lý an toàn các đường return và exception. Khi cleanup cũng thất bại, cần giữ lại cả lỗi gốc lẫn lỗi cleanup; khi hiệu ứng nghiệp vụ đã hoàn tất, cần compensation hoặc reconciliation thay vì coi đó là đóng tài nguyên. Cancellation, tác vụ đồng thời, release lặp và process chết đột ngột cũng cần được tính đến. Tiêm các provider qua hợp đồng nhỏ giúp kiểm thử từng failure path, xác định đúng owner và cô lập lỗi mà không buộc consumer biết chi tiết triển khai tài nguyên.
