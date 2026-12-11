# Chọn vòng đời phụ thuộc phù hợp với bên sử dụng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vòng đời của một dependency và mối liên hệ giữa vòng đời của nó với consumer.
- Phân biệt transient, scoped và singleton trong các container DI phổ biến.
- Nhận diện captive dependency, chia sẻ trạng thái không an toàn và lỗi giải phóng tài nguyên.
- Chọn vòng đời theo cách sử dụng, yêu cầu nhất quán, khả năng đồng thời và quyền sở hữu tài nguyên.
- Tạo scope phù hợp cho request, message hoặc công việc nền.
- Kiểm thử việc tạo, chia sẻ và giải phóng dependency theo vòng đời đã chọn.

## 1. Vòng đời phụ thuộc là gì?

Dependency Injection (DI) cho phép một thành phần nhận các phụ thuộc từ bên ngoài thay vì tự tạo chúng. Khi đăng ký một dependency vào container, ta còn phải quyết định **khi nào đối tượng được tạo, được chia sẻ trong phạm vi nào và khi nào được giải phóng**. Tập hợp các quyết định đó được gọi là vòng đời phụ thuộc (dependency lifetime).

Vòng đời ảnh hưởng trực tiếp đến hành vi của consumer. Cùng một interface có thể được hiện thực bởi một đối tượng mới mỗi lần sử dụng, một đối tượng dùng chung trong một request hoặc một đối tượng tồn tại suốt vòng đời ứng dụng. Chọn sai vòng đời có thể dẫn đến:

- Trạng thái bị chia sẻ giữa những request không liên quan.
- Dữ liệu cũ hoặc không nhất quán vì một đối tượng sống quá lâu.
- Tạo quá nhiều kết nối, client hoặc bộ phân tích gây lãng phí tài nguyên.
- Một đối tượng ngắn hạn bị giữ lại bởi consumer sống lâu hơn.
- Tài nguyên không được giải phóng đúng lúc.
- Race condition khi nhiều consumer cùng sử dụng một instance không an toàn với truy cập đồng thời.

Vì vậy, không nên chọn lifetime chỉ dựa trên việc một đối tượng “nhẹ” hay “nặng”. Cần xem **consumer sử dụng nó như thế nào, dữ liệu nào nó giữ, nó có thể được gọi đồng thời hay không và ai chịu trách nhiệm kết thúc vòng đời**.

## 2. Ba vòng đời DI thường gặp

Tên gọi và chi tiết thực thi khác nhau giữa các framework, nhưng ba nhóm phổ biến là transient, scoped và singleton.

### 2.1. Transient: tạo instance mới khi được yêu cầu

Transient thường có nghĩa container tạo một instance mới mỗi lần dependency được resolve. Nếu một consumer nhận transient qua constructor, instance đó được tạo khi consumer được tạo. Nó sẽ tiếp tục được giữ bởi consumer cho đến khi consumer không còn tham chiếu hoặc vòng đời chứa nó kết thúc.

Phù hợp khi:

- Đối tượng nhẹ, ít tốn chi phí khởi tạo.
- Không cần chia sẻ trạng thái giữa các consumer.
- Đối tượng giữ dữ liệu tạm thời của một thao tác.
- Mỗi lần sử dụng cần một instance độc lập.

Ví dụ, một formatter không giữ trạng thái có thể được đăng ký transient:

~~~csharp
services.AddTransient<IInvoiceFormatter, InvoiceFormatter>();
~~~

Transient không có nghĩa đối tượng tự biến mất ngay sau một lời gọi phương thức. Nếu một singleton nhận transient trong constructor, singleton sẽ giữ tham chiếu đó trong suốt vòng đời của nó. Instance transient khi ấy có vòng đời thực tế dài như consumer đang giữ nó.

### 2.2. Scoped: chia sẻ trong một scope

Scoped có nghĩa container tạo một instance cho mỗi scope và tái sử dụng instance đó trong phạm vi scope ấy. Scope có thể tương ứng với HTTP request trong web application, nhưng không nhất thiết phải như vậy. Ứng dụng nền có thể tạo một scope cho mỗi message, mỗi job hoặc mỗi đơn vị công việc.

Phù hợp khi:

- Nhiều thành phần trong cùng một đơn vị công việc cần dùng chung một context.
- Đối tượng giữ trạng thái chỉ có ý nghĩa trong một request hoặc transaction.
- Cần chia sẻ một đơn vị làm việc, identity context hoặc dữ liệu được tải trong phạm vi thao tác.
- Khi scope kết thúc, các dependency liên quan cần được giải phóng.

Ví dụ với ứng dụng web .NET:

~~~csharp
services.AddScoped<IOrderRepository, OrderRepository>();
services.AddScoped<CheckoutService>();
~~~

Trong một HTTP request, CheckoutService và các thành phần khác resolve IOrderRepository từ cùng scope sẽ nhận cùng instance. Request tiếp theo nhận scope mới và instance khác.

Scoped không tự động bảo đảm mọi thao tác trong scope chạy tuần tự. Nếu cùng một scoped object được gọi đồng thời từ nhiều task, nó vẫn cần an toàn với concurrency hoặc phải được sử dụng theo cách không tạo truy cập đồng thời.

### 2.3. Singleton: một instance dùng chung trong container hoặc ứng dụng

Singleton thường có nghĩa container tạo một instance và chia sẻ nó cho mọi consumer trong phạm vi container hoặc host. Instance tồn tại đến khi container được dispose hoặc ứng dụng kết thúc.

Phù hợp khi:

- Đối tượng không giữ trạng thái theo request hoặc trạng thái của nó được bảo vệ an toàn.
- Dữ liệu dùng chung cần được cache hoặc quản lý tập trung.
- Chi phí khởi tạo lớn và việc chia sẻ có ý nghĩa.
- Đối tượng được thiết kế để phục vụ nhiều consumer đồng thời.

Ví dụ:

~~~csharp
services.AddSingleton<IClock, SystemClock>();
services.AddSingleton<CurrencyMetadata>();
~~~

Một clock không trạng thái hoặc metadata bất biến thường có thể được chia sẻ. Nhưng một singleton chứa CurrentUserId, CurrentOrder hoặc một DbContext dùng chung giữa các request sẽ tạo rủi ro nghiêm trọng.

Singleton không đồng nghĩa với “chỉ tạo đúng một đối tượng trong toàn bộ hệ thống”. Nhiều container, process hoặc host có thể có singleton riêng. Trong môi trường nhiều instance, singleton trong bộ nhớ không phải cơ chế đồng bộ trạng thái phân tán.

## 3. So sánh và chọn lifetime ban đầu

| Lifetime | Quy tắc tạo thường gặp | Phạm vi chia sẻ | Ví dụ phù hợp |
| --- | --- | --- | --- |
| Transient | Instance mới mỗi lần resolve. | Consumer nhận instance đó và các đối tượng giữ tham chiếu đến nó. | Formatter, validator không giữ trạng thái. |
| Scoped | Một instance trong mỗi scope. | Các consumer resolve trong cùng scope. | Unit of work, repository gắn với context của request. |
| Singleton | Một instance trong container/host. | Mọi consumer trong phạm vi container. | Clock, metadata bất biến, cache có đồng bộ. |

Đây là điểm khởi đầu, không phải quy tắc cứng. Lifetime thực tế còn phụ thuộc vào container, cách tạo scope, cách giữ tham chiếu và cơ chế dispose. Hãy đọc hợp đồng của framework đang dùng trước khi dựa vào chi tiết như thời điểm khởi tạo lazy hoặc thứ tự giải phóng.

## 4. Chọn vòng đời từ cách consumer sử dụng dependency

Hãy bắt đầu bằng consumer, không bắt đầu bằng loại lớp hoặc tên interface. Với mỗi dependency, trả lời các câu hỏi sau.

### 4.1. Consumer cần trạng thái trong bao lâu?

- Chỉ trong một phép tính hoặc một thao tác nhỏ: transient có thể phù hợp.
- Trong suốt một request, message hoặc transaction: scoped thường phù hợp.
- Qua nhiều request hoặc toàn bộ thời gian chạy ứng dụng: singleton chỉ phù hợp nếu trạng thái được thiết kế để chia sẻ.

Nếu dependency giữ thông tin người dùng hiện tại, thông tin đó thường thuộc request hoặc execution context. Lưu nó trong singleton có thể khiến dữ liệu của người dùng này rò sang request của người dùng khác.

### 4.2. Những consumer nào cần cùng một instance?

Nếu nhiều thành phần trong cùng một use case cần cùng một đơn vị làm việc, scoped có thể giúp chúng chia sẻ context và transaction. Nếu mỗi lần gọi cần trạng thái riêng, transient có thể phù hợp hơn.

Đừng chia sẻ một instance chỉ vì nhiều consumer cùng dùng một interface. Chúng có thể cần cùng capability nhưng có yêu cầu trạng thái và vòng đời khác nhau.

### 4.3. Dependency có an toàn khi được gọi đồng thời không?

Singleton có thể được nhiều request gọi cùng lúc. Nếu đối tượng có trạng thái mutable mà không có đồng bộ hóa phù hợp, các request có thể ghi đè dữ liệu của nhau.

Transient giảm khả năng chia sẻ instance giữa các lần resolve, nhưng không bảo đảm tuyệt đối không có truy cập đồng thời. Một instance transient vẫn có thể được truyền cho nhiều task hoặc được giữ bởi một consumer sống lâu.

Scoped cũng không đồng nghĩa với single-threaded. Trong một request, ứng dụng có thể chạy nhiều task song song và cùng dùng một scoped dependency. Ví dụ, nhiều thao tác dùng chung một database context không an toàn với concurrent operations có thể gây lỗi dù context được đăng ký scoped.

### 4.4. Dependency có sở hữu tài nguyên cần giải phóng không?

Đối tượng có thể mở file, giữ connection, đăng ký callback, tạo timer hoặc giữ handle hệ thống. Hãy xác định ai sở hữu tài nguyên và ai chịu trách nhiệm dispose.

Một container thường giải phóng các đối tượng do nó tạo và quản lý theo quy tắc của framework. Nếu ứng dụng tự tạo dependency bằng factory hoặc new, cần xác định rõ nơi giải phóng. Không để nhiều bên cùng nghĩ bên kia sẽ dispose tài nguyên.

### 4.5. Khởi tạo có tốn kém hoặc có tác dụng phụ không?

Nếu mỗi lần resolve đều mở kết nối mới hoặc tải cấu hình lớn, transient có thể tạo chi phí cao. Tuy nhiên, không nên biến mọi đối tượng đắt tiền thành singleton nếu nó giữ trạng thái không an toàn. Hãy xem xét connection pool, factory, cache hoặc một abstraction được thiết kế để tái sử dụng tài nguyên.

## 5. Captive dependency: lỗi khi consumer giữ dependency lâu hơn dự kiến

**Captive dependency** xảy ra khi một consumer có lifetime dài hơn giữ một dependency được đăng ký với lifetime ngắn hơn, khiến dependency ngắn hạn bị giữ lại lâu hơn phạm vi dự kiến.

Ví dụ, một singleton nhận scoped repository:

~~~csharp
services.AddScoped<IOrderRepository, OrderRepository>();
services.AddSingleton<DailySummaryJob>();

public sealed class DailySummaryJob
{
    private readonly IOrderRepository _orders;

    public DailySummaryJob(IOrderRepository orders)
    {
        _orders = orders;
    }
}
~~~

DailySummaryJob tồn tại lâu, nhưng IOrderRepository được thiết kế để tồn tại trong một scope. Nếu container cho phép resolve cấu trúc này, repository có thể bị giữ lại và sử dụng qua nhiều lần chạy job, vượt quá phạm vi mà nó được thiết kế. Nếu repository dựa trên một scoped context, trạng thái hoặc transaction có thể bị dùng sai.

Một số container phát hiện và từ chối một số dạng captive dependency; một số cấu hình khác có thể cho phép. Không nên dựa vào việc container có báo lỗi hay không. Hãy kiểm tra lifetime graph của ứng dụng.

### 5.1. Quy tắc tổng quát

Một consumer thường không nên giữ dependency có vòng đời ngắn hơn nó, trừ khi có cơ chế rõ ràng để tạo và kết thúc scope hoặc factory tạo instance mới theo từng lần sử dụng.

Ví dụ:

- Singleton có thể dùng singleton.
- Scoped có thể dùng scoped hoặc transient phù hợp.
- Transient có thể nhận dependency có lifetime dài hơn, nếu hợp đồng và quyền sở hữu phù hợp.
- Singleton cần scoped dependency nên tạo scope cho mỗi đơn vị công việc thay vì giữ scoped object trong constructor.

Đây là quy tắc thực hành phổ biến; cần kiểm tra chi tiết container và cơ chế scope cụ thể.

### 5.2. Dùng scope factory trong background service

Một worker sống suốt thời gian ứng dụng không nên giữ một scoped repository từ lúc khởi tạo. Thay vào đó, tạo scope cho từng message hoặc từng lần xử lý:

~~~csharp
public sealed class InvoiceWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IMessageQueue _queue;

    public InvoiceWorker(
        IServiceScopeFactory scopeFactory,
        IMessageQueue queue)
    {
        _scopeFactory = scopeFactory;
        _queue = queue;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            var message = await _queue.ReceiveAsync(stoppingToken);
            if (message is null)
                continue;

            await using var scope = _scopeFactory.CreateAsyncScope();
            var handler = scope.ServiceProvider
                .GetRequiredService<IInvoiceMessageHandler>();

            await handler.HandleAsync(message, stoppingToken);
        }
    }
}
~~~

Mỗi message được xử lý trong scope riêng. Khi xử lý xong, scope được dispose và các dependency scoped thuộc scope đó được giải phóng theo cơ chế của container. Trong hệ thống thực tế, cần bổ sung acknowledgement, retry và xử lý lỗi của queue theo hợp đồng message.

Nếu worker xử lý nhiều message song song, mỗi message nên có scope riêng. Không chia sẻ cùng một scoped handler hoặc database context cho nhiều message đồng thời trừ khi chúng được thiết kế rõ ràng để hỗ trợ điều đó.

## 6. Vòng đời của consumer và dependency cần khớp với đơn vị công việc

Một đơn vị công việc (unit of work) là phạm vi mà các thao tác cần phối hợp cùng một context hoặc cùng một tập quy tắc nhất quán. Nó có thể là:

- Một HTTP request.
- Một message được xử lý.
- Một lần chạy scheduled job.
- Một lệnh nghiệp vụ.
- Một transaction hoặc batch có ranh giới rõ.

Nếu nhiều repository cần dùng chung transaction, chúng thường cần chia sẻ cùng một database context hoặc unit of work trong scope đó. Nếu mỗi repository tự tạo context riêng, các thao tác có thể không nằm trong cùng transaction.

Ngược lại, nếu một request gọi hai use case độc lập và mỗi use case cần transaction riêng, chia sẻ một scope quá rộng có thể làm transaction kéo dài và giữ tài nguyên lâu hơn cần thiết. Hãy xác định ranh giới nhất quán theo nghiệp vụ, không chỉ theo ranh giới HTTP.

### 6.1. Request scope

Trong web application, request scope thường thuận tiện cho:

- Current user context được xác thực cho request.
- Repository và unit of work dùng trong request.
- Dịch vụ ứng dụng có trạng thái tạm thời theo request.
- Bộ thu thập thông tin request hoặc correlation context.

Không đưa thông tin riêng của request vào singleton. Nếu một singleton cần đọc thông tin context, hãy truyền dữ liệu cần thiết vào phương thức hoặc dùng một abstraction context có cơ chế lưu trữ an toàn theo execution context, đồng thời hiểu rõ giới hạn của framework.

### 6.2. Message scope

Với message consumer, mỗi message thường là một đơn vị công việc độc lập. Tạo scope cho từng message giúp repository, handler và unit of work được giải phóng sau khi xử lý xong.

Nếu message được xử lý lại, scope mới giúp tránh mang theo trạng thái của lần thử trước. Tuy nhiên, scope mới không tự bảo đảm xử lý idempotent; consumer vẫn cần khóa nghiệp vụ, deduplication hoặc cơ chế idempotency phù hợp.

### 6.3. Job scope

Một scheduled job có thể chạy trong thời gian dài và xử lý nhiều bản ghi. Nếu toàn bộ job dùng một scope, các dependency scoped có thể giữ connection hoặc tracking state quá lâu. Cân nhắc tạo scope theo batch hoặc theo từng bản ghi tùy nhu cầu transaction, hiệu năng và tính nhất quán.

Không chia scope quá nhỏ nếu điều đó làm mất transaction cần thiết. Ví dụ, nếu một batch cần commit toàn bộ hoặc rollback toàn bộ, scope và transaction phải bao phủ đúng batch đó.

## 7. Singleton và trạng thái dùng chung

Singleton thường là nguồn contention vì nhiều consumer cùng truy cập một instance. Trước khi đăng ký singleton, hãy kiểm tra trạng thái bên trong.

### 7.1. Singleton không trạng thái hoặc bất biến

Một formatter thuần, clock hoặc bộ metadata bất biến thường dễ chia sẻ. Nếu đối tượng chỉ đọc cấu hình bất biến và không sửa trạng thái sau khởi tạo, nguy cơ race thấp hơn.

### 7.2. Singleton có trạng thái mutable

Cache, registry, metrics collector hoặc scheduler có thể cần trạng thái mutable. Chúng phải có chính sách đồng bộ hóa rõ ràng:

- Dùng cấu trúc dữ liệu an toàn với concurrency.
- Giới hạn vùng cập nhật trạng thái.
- Không trả tham chiếu mutable nội bộ cho caller nếu caller có thể sửa tùy ý.
- Xác định thời hạn, invalidation và giới hạn kích thước của cache.
- Theo dõi contention và hành vi khi nhiều consumer cập nhật cùng lúc.

Ví dụ, một singleton lưu CurrentCustomerId là thiết kế sai nếu giá trị này thay đổi theo request. Trong khi đó, một singleton CurrencyMetadataCache có thể hợp lý nếu dữ liệu được tải và cập nhật theo cơ chế an toàn, và mọi consumer chỉ đọc snapshot hợp lệ.

### 7.3. Singleton không phải nơi lưu mọi trạng thái dùng chung

Việc đăng ký một object singleton không biến nó thành một hệ thống lưu trữ phân tán. Mỗi process có thể có instance riêng và dữ liệu sẽ mất khi process khởi động lại nếu không có persistence. Nếu nhiều instance cần cùng một trạng thái, hãy dùng nguồn dữ liệu hoặc cơ chế phối hợp phù hợp.

## 8. Factory và tạo dependency theo nhu cầu

Có trường hợp consumer cần một dependency mới cho mỗi thao tác hoặc cần chọn implementation theo đầu vào. Constructor injection trực tiếp có thể không phù hợp nếu nó buộc consumer giữ một instance sống lâu.

Factory cho phép consumer yêu cầu một instance tại thời điểm cần:

~~~ts
interface ExportSession {
  export(report: Report): Promise<ExportResult>;
  close(): Promise<void>;
}

interface ExportSessionFactory {
  create(format: ExportFormat): Promise<ExportSession>;
}

class ExportService {
  constructor(private readonly sessions: ExportSessionFactory) {}

  async run(report: Report, format: ExportFormat): Promise<ExportResult> {
    const session = await this.sessions.create(format);
    try {
      return await session.export(report);
    } finally {
      await session.close();
    }
  }
}
~~~

Factory có thể tạo session riêng theo định dạng hoặc theo thao tác. Consumer chịu trách nhiệm kết thúc session theo hợp đồng. Nếu container sở hữu đối tượng, cần tránh dispose thủ công một instance mà container còn quản lý; quy tắc sở hữu phải rõ ràng.

Factory cũng hữu ích khi:

- Dependency cần tham số runtime mà container không biết trước.
- Một thao tác cần nhiều instance độc lập.
- Tài nguyên cần được tạo và giải phóng trong một block cụ thể.
- Consumer cần lựa chọn một trong nhiều implementation theo chính sách.

Không nên dùng factory chỉ để che giấu một constructor đơn giản. Factory có giá trị khi nó làm rõ quyền sở hữu, thời điểm tạo hoặc lựa chọn triển khai.

## 9. Vòng đời đối tượng và pooling tài nguyên là hai quyết định khác nhau

Một số tài nguyên có chi phí khởi tạo cao nhưng không nên dùng chung trực tiếp như một object mutable. Khi đó, pooling có thể phù hợp.

Ví dụ, connection pool tái sử dụng kết nối vật lý trong khi mỗi thao tác mượn một connection và trả lại pool sau khi hoàn tất. Consumer không nên giữ connection vô thời hạn hoặc giả định rằng một connection có thể được dùng đồng thời bởi nhiều thao tác.

Phân biệt:

- **Object lifetime:** thời gian một instance được giữ và chia sẻ.
- **Resource lifetime:** thời gian một tài nguyên bên dưới được tạo, mượn, sử dụng và trả lại.
- **Pool lifetime:** thời gian pool tồn tại và quản lý tập tài nguyên có thể tái sử dụng.

Một repository scoped có thể mượn connection từ pool trong từng transaction. Repository kết thúc scope thì transaction được đóng và connection được trả lại pool; pool vẫn tiếp tục sống lâu hơn request.

Đừng biến connection hoặc session có trạng thái thành singleton chỉ vì tạo nó tốn kém. Hãy dùng pooling hoặc factory được thiết kế để quản lý việc tái sử dụng an toàn.

## 10. Dispose và quyền sở hữu tài nguyên

Lifetime còn xác định ai chịu trách nhiệm giải phóng tài nguyên. Với đối tượng thực hiện IDisposable hoặc IAsyncDisposable trong .NET, container có thể theo dõi và dispose các instance do nó tạo khi scope hoặc container kết thúc.

Một số nguyên tắc:

- Nếu container tạo và sở hữu instance, để container giải phóng theo lifetime đã đăng ký.
- Nếu ứng dụng tự tạo đối tượng bằng factory, factory hoặc caller phải có hợp đồng rõ về quyền sở hữu và disposal.
- Dùng using hoặc await using cho tài nguyên có phạm vi xác định.
- Không trả một đối tượng đã dispose cho consumer khác.
- Không giữ tài nguyên scoped trong singleton hoặc cache sau khi scope đã kết thúc.
- Đảm bảo hủy tác vụ và giải phóng tài nguyên khi request hoặc job bị cancel.

Một lỗi phổ biến là resolve một scoped service trong scope, lưu nó vào biến static hoặc singleton rồi dùng sau khi scope đã dispose. Tham chiếu vẫn tồn tại trong bộ nhớ nhưng tài nguyên bên dưới có thể đã đóng, dẫn đến lỗi khó đoán.

## 11. Ví dụ chọn lifetime cho một ứng dụng đặt hàng

Giả sử ứng dụng có các thành phần:

- OrderService xử lý use case đặt hàng.
- OrderRepository đọc và ghi đơn hàng.
- CurrentUserContext chứa danh tính của request hiện tại.
- CurrencyMetadata chứa metadata tiền tệ bất biến.
- OrderNumberGenerator tạo mã đơn.
- NotificationClient gửi thông báo qua dịch vụ bên ngoài.

Một cách xem xét ban đầu:

| Dependency | Lifetime có thể phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| OrderService | Scoped hoặc transient | Phụ thuộc vào unit of work và cách container tạo use case. |
| OrderRepository | Scoped | Thường chia sẻ database context/transaction trong một đơn vị công việc. |
| CurrentUserContext | Scoped hoặc execution-context-aware | Giá trị thay đổi theo request/message, không được rò giữa consumer. |
| CurrencyMetadata | Singleton | Có thể chia sẻ nếu dữ liệu bất biến hoặc cache được đồng bộ an toàn. |
| OrderNumberGenerator | Tùy thiết kế | Stateless generator có thể singleton; generator giữ trạng thái hoặc sequence cần cơ chế cấp mã an toàn. |
| NotificationClient | Tùy thư viện/client factory | Client có thể được tái sử dụng nếu được thiết kế thread-safe; tài nguyên kết nối thường được quản lý qua pool. |

Không có câu trả lời tuyệt đối chỉ dựa trên tên lớp. Ví dụ, OrderNumberGenerator nếu gọi một dịch vụ cấp mã từ xa có thể là singleton client không trạng thái; nếu nó tự tăng một biến đếm trong bộ nhớ, phải xem phạm vi nhiều instance và độ bền dữ liệu trước khi chọn lifetime.

## 12. Kiểm thử vòng đời dependency

Kiểm thử không chỉ xác minh một service được tạo thành công. Cần xác minh việc chia sẻ và giải phóng đúng như hợp đồng.

### 12.1. Kiểm tra identity trong cùng và khác scope

Với scoped service, hai lần resolve trong cùng scope nên trả cùng instance; scope khác nên nhận instance khác. Với transient, hai lần resolve thường tạo instance khác. Với singleton, các scope trong cùng container thường nhận cùng instance.

Pseudocode:

~~~csharp
using var scopeA = provider.CreateScope();
var firstA = scopeA.ServiceProvider.GetRequiredService<RequestContext>();
var secondA = scopeA.ServiceProvider.GetRequiredService<RequestContext>();

using var scopeB = provider.CreateScope();
var firstB = scopeB.ServiceProvider.GetRequiredService<RequestContext>();

Assert.Same(firstA, secondA);
Assert.NotSame(firstA, firstB);
~~~

Ví dụ giả định RequestContext được đăng ký scoped. Cú pháp và khả năng kiểm tra phụ thuộc container thực tế.

### 12.2. Kiểm tra disposal

Tạo một fake có ghi nhận khi Dispose hoặc DisposeAsync được gọi. Kết thúc scope và xác minh dependency scoped được giải phóng. Kiểm tra cả trường hợp exception hoặc cancellation để bảo đảm scope vẫn được kết thúc.

### 12.3. Kiểm tra không rò trạng thái giữa consumer

Tạo hai scope với hai user context khác nhau. Xác minh request A không nhìn thấy user ID của request B. Nếu có singleton cache, kiểm tra key và dữ liệu cache không trộn thông tin riêng của từng người dùng.

### 12.4. Kiểm tra concurrency

Nếu singleton có trạng thái mutable, chạy nhiều tác vụ đồng thời và xác minh invariant của nó. Với scoped dependency, kiểm tra xem một scope có bị sử dụng song song hay không và implementation có hỗ trợ trường hợp đó không.

### 12.5. Kiểm tra lifetime graph

Khởi động container trong kiểm thử cấu hình để phát hiện việc singleton giữ scoped dependency hoặc dependency không thể resolve. Bật chế độ validate scopes nếu framework hỗ trợ. Kiểm tra cả đường khởi tạo qua factory, property injection hoặc service locator, không chỉ constructor.

## 13. Quy trình chọn vòng đời phù hợp

Khi đăng ký một dependency mới, hãy đi theo trình tự:

1. **Xác định consumer:** thành phần nào sử dụng dependency và nó sống bao lâu?
2. **Xác định đơn vị công việc:** request, message, job, transaction hay toàn bộ ứng dụng?
3. **Kiểm tra trạng thái:** dependency có giữ dữ liệu theo consumer, trạng thái mutable dùng chung hay chỉ dữ liệu bất biến?
4. **Kiểm tra concurrency:** nhiều task hoặc request có thể gọi cùng instance cùng lúc không?
5. **Kiểm tra tài nguyên:** có connection, file, timer hoặc handle cần dispose không? Ai sở hữu nó?
6. **Chọn lifetime ban đầu:** transient cho instance độc lập, scoped cho một đơn vị công việc, singleton cho trạng thái dùng chung được thiết kế an toàn.
7. **Kiểm tra lifetime graph:** consumer có giữ dependency ngắn hạn lâu hơn dự kiến không? Có captive dependency không?
8. **Tạo scope hoặc factory khi cần:** đặc biệt với background worker, message handler và tài nguyên theo thao tác.
9. **Kiểm thử identity, disposal và concurrency:** xác minh hành vi thực tế của container.
10. **Đo chi phí:** theo dõi số lần tạo instance, thời gian khởi tạo, connection usage, contention và bộ nhớ.

Nếu chưa chắc, bắt đầu với lifetime ngắn và quyền sở hữu rõ thường dễ suy luận hơn việc chia sẻ trạng thái toàn cục. Sau đó đo chi phí và chỉ mở rộng lifetime khi có bằng chứng rằng việc tái sử dụng mang lại lợi ích mà vẫn giữ an toàn.

## 14. Những sai lầm thường gặp

**Đăng ký mọi service là singleton để giảm khởi tạo.** Cách này có thể chia sẻ trạng thái request và tạo race condition. Chỉ dùng singleton cho đối tượng có thể chia sẻ an toàn.

**Cho rằng transient luôn ngắn hạn.** Consumer có lifetime dài có thể giữ instance transient rất lâu. Hãy xem lifetime thực tế của đồ thị tham chiếu.

**Inject scoped dependency vào singleton.** Đây là captive dependency. Dùng scope factory để tạo một scope theo từng đơn vị công việc.

**Cho rằng một request scope không có concurrency.** Một request có thể chạy nhiều task song song. Không dùng chung một dependency không thread-safe giữa các task đồng thời.

**Tạo scope cho từng bước quá nhỏ.** Các repository có thể mất khả năng chia sẻ cùng unit of work hoặc transaction. Scope phải phù hợp với ranh giới nhất quán nghiệp vụ.

**Giữ scoped object sau khi scope kết thúc.** Đối tượng có thể đã dispose hoặc giữ tài nguyên không còn hợp lệ. Không lưu tham chiếu scoped trong static field, singleton hoặc callback sống lâu.

**Dùng singleton thay cho pooling.** Một connection hoặc session có trạng thái không nhất thiết an toàn khi chia sẻ. Dùng pool hoặc factory chuyên dụng để quản lý tài nguyên.

**Chỉ kiểm thử cấu hình DI bằng cách resolve thành công.** Cần kiểm tra identity, scope isolation, disposal và truy cập đồng thời.

## 15. Checklist review

- Lifetime được chọn dựa trên cách consumer sử dụng dependency chưa?
- Đơn vị công việc và phạm vi chia sẻ có được xác định rõ không?
- Dependency có giữ trạng thái riêng của request hoặc message không?
- Singleton có an toàn khi nhiều consumer gọi đồng thời không?
- Consumer dài hạn có giữ dependency scoped hoặc transient ngoài dự kiến không?
- Background worker có tạo scope cho từng message hoặc job phù hợp không?
- Các thành phần cần chung transaction có dùng cùng unit of work không?
- Quyền sở hữu và disposal của tài nguyên đã rõ chưa?
- Có nên dùng factory hoặc pool thay vì giữ một instance lâu dài không?
- Kiểm thử có xác minh identity, scope isolation, disposal và concurrency không?
- Lifetime graph có được validate khi ứng dụng khởi động không?
- Có số liệu về khởi tạo, bộ nhớ, connection usage và contention để đánh giá lựa chọn không?

Chọn vòng đời phụ thuộc phù hợp giúp consumer nhận đúng phạm vi trạng thái và tài nguyên mà nó cần. Transient, scoped và singleton là các công cụ quản lý việc tạo và chia sẻ instance; chúng chỉ phát huy tác dụng khi khớp với đơn vị công việc, concurrency và quyền sở hữu. Khi lifetime graph rõ ràng, scope được kết thúc đúng lúc và các dependency dùng chung được thiết kế an toàn, hệ thống giảm được lỗi rò trạng thái, captive dependency và tranh chấp tài nguyên.
