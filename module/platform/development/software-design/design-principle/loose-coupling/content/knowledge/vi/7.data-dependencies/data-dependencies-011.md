# Quản lý bản sao dữ liệu đọc và yêu cầu nhất quán

## Mục tiêu

Một hệ thống có thể tạo bản sao dữ liệu để phục vụ truy vấn mà không buộc mọi thao tác đọc phải chạy trên nơi ghi dữ liệu chính. Bản sao đọc giúp phân tán tải, tạo mô hình dữ liệu phù hợp cho truy vấn và tách người sử dụng khỏi cấu trúc lưu trữ của thành phần sở hữu dữ liệu. Tuy nhiên, bản sao có thể cập nhật chậm hơn nguồn, nên hai lần đọc liên tiếp có thể quan sát những trạng thái khác nhau.

Thiết kế liên kết lỏng cần quản lý cả hai mặt: **ai sở hữu dữ liệu gốc và hợp đồng nhất quán mà bên đọc được phép kỳ vọng**. Nếu API chỉ nói “đọc đơn hàng” mà không mô tả độ mới, thứ tự cập nhật hoặc hành vi sau khi ghi, bên gọi có thể vô tình dựa vào dữ liệu cũ như thể đó là dữ liệu mới nhất.

Bài học này giải thích vai trò của bản sao đọc, các mức bảo đảm nhất quán, cách biểu đạt yêu cầu theo từng use case và cách xử lý độ trễ sao chép. Trọng tâm là giữ hợp đồng dữ liệu rõ ràng để có thể thay đổi cách triển khai đọc mà không làm các thành phần khác hiểu sai trạng thái nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt nguồn dữ liệu có thẩm quyền với bản sao hoặc projection phục vụ đọc.
- Giải thích vì sao bản sao đọc có thể bị trễ và ảnh hưởng của độ trễ đó.
- Chọn mức nhất quán phù hợp với yêu cầu của từng thao tác.
- Thiết kế hành vi read-your-writes, monotonic reads và giới hạn độ cũ của dữ liệu.
- Kiểm thử, giám sát và xử lý tình huống bản sao đọc chưa theo kịp nguồn.

## 1. Phân biệt dữ liệu gốc và bản sao phục vụ đọc

Trong một hệ thống, một thành phần nên có quyền sở hữu rõ ràng đối với dữ liệu và quy tắc cập nhật dữ liệu đó. Nơi sở hữu thường được xem là nguồn có thẩm quyền (source of truth). Các bản sao đọc được tạo ra từ nguồn này để phục vụ nhu cầu truy vấn, báo cáo hoặc tìm kiếm.

Ví dụ, dịch vụ đơn hàng quản lý trạng thái đơn hàng và ghi các thay đổi vào cơ sở dữ liệu chính. Một read replica có thể sao chép dữ liệu từ cơ sở dữ liệu chính để xử lý truy vấn danh sách đơn hàng. Một projection khác có thể tổng hợp thông tin đơn hàng, khách hàng và vận chuyển thành một cấu trúc thuận tiện cho màn hình chăm sóc khách hàng.

Các khái niệm cần phân biệt:

- **Nguồn có thẩm quyền:** nơi quyết định trạng thái hợp lệ và chấp nhận các thay đổi chính thức.
- **Read replica:** bản sao dữ liệu được duy trì từ cơ sở dữ liệu nguồn, thường có schema gần với nguồn và phục vụ truy vấn đọc.
- **Read model hoặc projection:** cấu trúc dữ liệu được tạo ra cho một mục đích truy vấn cụ thể; có thể tổng hợp, đổi tên hoặc biến đổi dữ liệu nguồn.
- **Cache:** bản lưu tạm kết quả hoặc dữ liệu để giảm chi phí truy cập; dữ liệu có thể hết hạn hoặc bị loại bỏ và cần được nạp lại.
- **Snapshot:** ảnh chụp trạng thái tại một thời điểm hoặc một phiên bản dữ liệu xác định.

Các hình thức này đều có thể chứa dữ liệu sao chép, nhưng có vòng đời và hợp đồng khác nhau. Read replica thường sao chép thay đổi ở mức cơ sở dữ liệu. Projection được xây dựng theo mô hình truy vấn. Cache thường ưu tiên tốc độ và có chính sách hết hạn. Snapshot thể hiện một phiên bản cố định.

Bản sao đọc không tự trở thành nơi có thẩm quyền chỉ vì nó chứa các trường giống nguồn. Nếu bên đọc được phép sửa bản sao rồi coi thay đổi đó là trạng thái nghiệp vụ chính thức, hệ thống sẽ có nhiều nơi cùng sở hữu dữ liệu và khó xác định kết quả nào là đúng.

## 2. Vì sao tạo bản sao đọc?

Một hệ thống có thể tạo bản sao đọc vì nhiều lý do:

1. **Phân tán tải đọc:** truy vấn báo cáo hoặc danh sách lớn không chiếm toàn bộ tài nguyên của nơi xử lý ghi.
2. **Tổ chức dữ liệu theo nhu cầu truy vấn:** projection có thể lưu sẵn tổng tiền, trạng thái giao hàng hoặc thông tin đã tổng hợp để tránh nhiều phép nối.
3. **Cô lập mô hình nội bộ:** bên sử dụng đọc qua một hợp đồng hoặc read model phù hợp, không cần biết cấu trúc bảng ghi.
4. **Hỗ trợ quy mô và quyền sở hữu độc lập:** nhóm sở hữu dữ liệu có thể cung cấp một luồng sự kiện hoặc read API cho nhiều bên tiêu thụ.
5. **Phục vụ truy vấn chuyên biệt:** tìm kiếm toàn văn, phân tích hoặc dashboard có thể dùng kho đọc riêng phù hợp với loại truy vấn.

Sơ đồ khái quát:

~~~mermaid
flowchart LR
    C[Command / thao tác ghi] --> W[Write service]
    W --> DB[(Nguồn dữ liệu có thẩm quyền)]
    DB --> R[Đồng bộ bản sao]
    R --> RR[(Read replica)]
    RR --> Q[Read API]
    Q --> U[Ứng dụng sử dụng]
    DB --> E[Outbox / sự kiện thay đổi]
    E --> P[Projection consumer]
    P --> RM[(Read model)]
    RM --> Q2[Query API]
    Q2 --> U
~~~

Read replica và projection có thể được triển khai theo những cách khác nhau. Điểm chung là dữ liệu đọc được dẫn xuất từ nguồn có thẩm quyền, nên cần một quy tắc rõ ràng về cập nhật và độ mới.

Bản sao đọc cũng có chi phí: thêm hạ tầng, lưu trữ, luồng đồng bộ, giám sát độ trễ, xử lý lỗi và kiểm thử tính nhất quán. Không nên tạo bản sao chỉ vì một thành phần muốn tránh gọi API của chủ sở hữu dữ liệu. Nếu tải thấp và truy vấn đơn giản, đọc qua API chính thức có thể dễ hiểu và ít vận hành hơn.

## 3. Hiểu độ trễ sao chép và dữ liệu cũ

Khi một thay đổi được ghi vào nguồn, bản sao cần thời gian để nhận và áp dụng thay đổi. Khoảng thời gian từ khi nguồn chấp nhận thay đổi đến khi bản sao phản ánh thay đổi đó được gọi là độ trễ sao chép (replication lag) hoặc độ trễ cập nhật projection.

Ví dụ:

1. Khách đặt hàng; dịch vụ đơn hàng ghi trạng thái `PLACED` vào nguồn chính.
2. Nguồn xác nhận giao dịch thành công.
3. Projection cập nhật danh sách đơn hàng sau khi nhận sự kiện.
4. Trong khoảng giữa bước 2 và bước 3, truy vấn trên read model có thể vẫn trả về trạng thái cũ hoặc chưa thấy đơn hàng.

Đây không nhất thiết là lỗi dữ liệu. Nó là hệ quả của cách cập nhật bất đồng bộ. Vấn đề xuất hiện khi hợp đồng không nói rõ điều này và bên sử dụng giả định mọi truy vấn đều phản ánh ngay lần ghi vừa hoàn tất.

Độ trễ có thể do:

- Hàng đợi hoặc luồng sự kiện đang tồn đọng.
- Replica phải áp dụng nhiều giao dịch hơn khả năng xử lý hiện tại.
- Consumer bị lỗi, dừng hoặc phải retry.
- Mạng, tài nguyên hoặc hệ thống lưu trữ gặp sự cố.
- Một sự kiện lớn hoặc phép biến đổi projection tốn nhiều thời gian.
- Tác vụ bảo trì, triển khai hoặc thay đổi schema làm chậm quá trình cập nhật.

Cần phân biệt **độ trễ bình thường** với **consumer bị kẹt hoặc mất dữ liệu**. Một bản sao cập nhật chậm nhưng tiếp tục tiến lên khác với một projection không còn nhận sự kiện. Vì vậy, hệ thống cần theo dõi watermark, phiên bản đã áp dụng, thời điểm sự kiện cuối cùng và kích thước hàng đợi.

## 4. Các mức yêu cầu nhất quán

Không phải mọi thao tác đọc đều cần dữ liệu mới nhất tuyệt đối. Mức nhất quán phù hợp phụ thuộc vào quyết định mà bên sử dụng sẽ đưa ra dựa trên kết quả.

### 4.1. Nhất quán mạnh (strong consistency)

Với yêu cầu nhất quán mạnh, thao tác đọc phải quan sát được trạng thái đã được xác nhận theo thứ tự nhất quán của hệ thống, bao gồm các ghi đã hoàn tất trước thời điểm đọc theo bảo đảm được chọn. Một lần đọc không được trả về trạng thái cũ nếu hợp đồng yêu cầu đọc mới nhất.

Mức này phù hợp với các quyết định mà dữ liệu cũ có thể gây hậu quả trực tiếp, ví dụ:

- Kiểm tra số dư trước khi chấp nhận giao dịch tài chính.
- Kiểm tra tồn kho cuối cùng trước khi xác nhận giữ hàng nếu nghiệp vụ yêu cầu không bán vượt số lượng.
- Kiểm tra quyền sở hữu hoặc trạng thái hiện tại trước một thao tác nhạy cảm.
- Xác nhận một bước chuyển trạng thái mà điều kiện phải được đánh giá trên dữ liệu mới nhất.

Cách triển khai có thể là đọc từ nguồn chính, dùng giao dịch có mức cô lập phù hợp hoặc cơ chế đồng bộ đảm bảo bản sao đã áp dụng phiên bản cần thiết. Chỉ chuyển truy vấn sang read replica không tự bảo đảm nhất quán mạnh.

### 4.2. Nhất quán cuối cùng (eventual consistency)

Với nhất quán cuối cùng, nếu không có thay đổi mới và quá trình đồng bộ tiếp tục hoạt động, bản sao sẽ dần hội tụ về trạng thái của nguồn. Một truy vấn trong lúc cập nhật có thể quan sát dữ liệu cũ.

Mức này phù hợp với những nơi chấp nhận được độ trễ, chẳng hạn:

- Dashboard tổng hợp doanh thu.
- Danh sách hoạt động gần đây.
- Bộ lọc tìm kiếm sản phẩm.
- Báo cáo vận hành cập nhật theo lô hoặc theo sự kiện.
- Số liệu phân tích không dùng để chốt giao dịch.

Nhất quán cuối cùng không có nghĩa “dữ liệu có thể sai mãi mãi”. Hệ thống cần có điều kiện hội tụ, xử lý retry, phát hiện sự kiện bị mất và cơ chế tái tạo projection khi cần.

### 4.3. Nhất quán có giới hạn độ cũ (bounded staleness)

Một số use case chấp nhận dữ liệu trễ nhưng cần giới hạn rõ. Ví dụ, màn hình trạng thái vận chuyển có thể chấp nhận trễ vài giây, còn dashboard doanh thu có thể chấp nhận trễ vài phút.

Hợp đồng cần mô tả ngưỡng bằng một cách đo cụ thể, chẳng hạn:

- Dữ liệu đã áp dụng đến thời điểm hoặc phiên bản nào.
- Độ trễ tối đa mà hệ thống cam kết trong điều kiện vận hành bình thường.
- Hành vi khi vượt ngưỡng: đọc nguồn chính, trả lỗi tạm thời, đánh dấu dữ liệu cũ hoặc cho phép người dùng tiếp tục với cảnh báo.

Không nên ghi chung chung “dữ liệu gần thời gian thực” nếu không có ý nghĩa đo lường và hành vi khi không đạt yêu cầu.

### 4.4. Nhất quán theo phiên (session consistency)

Một người dùng có thể cần các lần đọc trong cùng phiên không đi lùi về trạng thái cũ hơn những gì họ đã thấy. Ví dụ, sau khi màn hình hiển thị đơn hàng đã được xác nhận, lần tải tiếp theo không nên hiển thị trạng thái trước đó chỉ vì request được gửi đến một replica chậm hơn.

Một bảo đảm liên quan là **monotonic reads**: trong cùng một phiên, dữ liệu quan sát được không lùi về một phiên bản cũ hơn đã được quan sát trước đó.

Có thể thực hiện bằng cách giữ phiên bản tối thiểu đã quan sát, định tuyến phiên đến replica đủ mới hoặc dùng một nguồn đọc có bảo đảm phù hợp. Việc chỉ dùng sticky session có thể giảm việc chuyển giữa các replica, nhưng không bảo đảm replica luôn bắt kịp nếu nó đang bị trễ.

## 5. Read-your-writes: đọc thấy thay đổi vừa ghi

**Read-your-writes consistency** là bảo đảm một người dùng hoặc một luồng nghiệp vụ có thể đọc thấy thay đổi mà chính nó vừa ghi sau khi thao tác ghi được xác nhận.

Ví dụ, khách cập nhật địa chỉ giao hàng và được báo thành công. Nếu màn hình tiếp theo đọc từ một replica chưa nhận thay đổi, khách có thể thấy địa chỉ cũ. Điều này làm giảm niềm tin và khiến người dùng thử cập nhật lại.

Một số cách triển khai:

1. **Đọc lại từ nguồn chính:** sau khi ghi, lần đọc tiếp theo đi đến nguồn có thẩm quyền.
2. **Chờ replica đạt phiên bản yêu cầu:** thao tác ghi trả về version hoặc commit position; lần đọc chỉ sử dụng replica đã áp dụng đến phiên bản đó.
3. **Đính kèm consistency token:** bên ghi trả về token, bên đọc gửi token này để yêu cầu dữ liệu ít nhất phải mới bằng phiên bản đã ghi.
4. **Giữ kết quả ghi trong phiên:** giao diện tạm thời hiển thị kết quả đã được xác nhận trong khi read model đang hội tụ, với quy tắc rõ về khi nào thay thế bằng dữ liệu đọc.

Ví dụ hợp đồng:

~~~java
record WriteReceipt(
    OrderId orderId,
    long committedVersion
) {}

record ReadRequirement(
    long atLeastVersion
) {}

Optional<OrderSummary> findOrder(
    OrderId orderId,
    ReadRequirement requirement
);
~~~

Trong ví dụ, `committedVersion` là một mốc phiên bản có ý nghĩa đối với nguồn dữ liệu. Read API phải định nghĩa nó được diễn giải ra sao, và phải làm gì nếu chưa có replica nào đạt mốc đó. Không nên dùng một số phiên bản tùy ý nếu các thành phần không có cùng cách hiểu về thứ tự.

Nếu không thể chờ, API có thể đọc nguồn chính hoặc trả trạng thái “chưa sẵn sàng đến phiên bản yêu cầu”. Trả dữ liệu cũ mà không nói rõ sẽ phá vỡ cam kết read-your-writes.

## 6. Chọn mức nhất quán theo từng use case

Không nên gắn một mức nhất quán duy nhất cho toàn bộ ứng dụng. Các thao tác khác nhau có hậu quả khác nhau khi dữ liệu cũ.

| Use case | Yêu cầu thường phù hợp | Lý do và hành vi gợi ý |
|---|---|---|
| Xác nhận thanh toán | Nhất quán mạnh theo nguồn có thẩm quyền | Không quyết định giao dịch dựa trên projection chậm |
| Giữ hàng cuối cùng | Nhất quán mạnh hoặc thao tác nguyên tử tại chủ sở hữu kho | Tránh hai đơn cùng nhận một đơn vị tồn kho |
| Màn hình sau khi cập nhật hồ sơ | Read-your-writes | Người dùng cần thấy thay đổi vừa được xác nhận |
| Danh sách đơn hàng gần đây | Read-your-writes hoặc nhất quán theo phiên | Tránh đơn hàng mới biến mất khỏi danh sách ngay sau khi tạo |
| Tìm kiếm sản phẩm | Nhất quán cuối cùng hoặc giới hạn độ cũ | Có thể chấp nhận cập nhật giá/tồn kho chậm trong giới hạn được nêu |
| Dashboard doanh thu | Nhất quán cuối cùng có watermark | Số liệu tổng hợp có thể trễ nhưng phải cho biết dữ liệu đến thời điểm nào |
| Báo cáo kiểm toán | Snapshot hoặc phiên bản nhất quán được xác định | Người đọc cần tái lập cùng một tập dữ liệu khi xem lại báo cáo |

Bảng là điểm khởi đầu, không phải quy tắc tuyệt đối. Ví dụ, màn hình tìm kiếm có thể hiển thị tồn kho ước lượng từ projection, nhưng nút “Đặt hàng” vẫn phải xác nhận giữ hàng ở dịch vụ kho có thẩm quyền. Một thông tin dùng để tham khảo có thể chấp nhận cũ; một quyết định ghi cần kiểm tra điều kiện mới nhất.

## 7. Thiết kế hợp đồng đọc để công bố độ mới

Một API đọc nên cho bên gọi biết loại dữ liệu và bảo đảm nhất quán mà nó cung cấp. Có thể mô tả trong tài liệu hợp đồng hoặc kiểu kết quả:

~~~java
enum Freshness {
    CURRENT,
    MAY_BE_STALE
}

record ReadMetadata(
    Instant generatedAt,
    long sourceVersion,
    Freshness freshness
) {}

record ReadResult<T>(
    T data,
    ReadMetadata metadata
) {}
~~~

`generatedAt` cho biết thời điểm projection được tạo hoặc cập nhật theo định nghĩa của hệ thống. `sourceVersion` giúp xác định phiên bản nguồn đã được áp dụng. `freshness` diễn đạt phân loại do hợp đồng quy định; nó không thay thế số liệu hoặc ngưỡng đo độ trễ.

Với một API dashboard, kết quả có thể bao gồm watermark:

~~~java
record SalesDashboard(
    Money revenue,
    long orders,
    Instant dataThrough
) {}
~~~

Trường `dataThrough` giúp người dùng biết số liệu được tổng hợp đến thời điểm nào. Nếu dữ liệu được cập nhật bất đồng bộ, hiển thị thời điểm này hữu ích hơn một nhãn mơ hồ như “live”.

Không nên thêm metadata vào mọi response nếu bên gọi không cần. Hãy công bố nó khi người dùng hoặc thành phần tiêu thụ cần quyết định dựa trên độ mới. Với API nội bộ, tài liệu hợp đồng có thể mô tả mức nhất quán mà không cần lặp lại metadata ở từng kết quả.

## 8. Xử lý khi bản sao đọc chưa theo kịp

Hợp đồng nhất quán cần mô tả hành vi khi bản sao không đáp ứng yêu cầu. Một số lựa chọn:

- **Fallback sang nguồn chính:** phù hợp với truy vấn quan trọng và có thể chịu tải thêm; cần tránh biến nguồn chính thành nút nghẽn.
- **Chờ đến khi đạt phiên bản:** phù hợp khi độ trễ thường ngắn và bên gọi có thể chờ trong thời hạn xác định.
- **Trả trạng thái chưa đủ mới:** phù hợp khi bên gọi có thể thử lại hoặc hiển thị trạng thái chờ.
- **Trả dữ liệu cũ kèm metadata:** phù hợp với màn hình tham khảo hoặc báo cáo chấp nhận được độ trễ.
- **Từ chối quyết định ghi:** nếu dữ liệu không đủ mới để kiểm tra bất biến, chuyển quyết định về thành phần có thẩm quyền.

Không nên âm thầm chuyển sang dữ liệu cũ khi yêu cầu của bên gọi là phải mới nhất. Cũng không nên fallback sang primary cho mọi truy vấn mà không tính đến tải, vì một sự cố replica có thể chuyển toàn bộ lưu lượng đọc về nguồn ghi.

Một ví dụ xử lý theo hợp đồng:

~~~java
ReadResult<OrderSummary> readOrder(
    OrderId id,
    ConsistencyRequirement requirement
) {
    return switch (requirement) {
        case EVENTUAL -> readModel.find(id);
        case READ_YOUR_WRITES -> readModel.findAtLeast(
            id,
            currentSessionVersion()
        );
        case STRONG -> authoritativeStore.findCurrent(id);
    };
}
~~~

Đây là mã minh họa cách phân loại yêu cầu. Triển khai thật cần định nghĩa timeout, cách chọn replica, cách kiểm tra version và cách báo lỗi khi không thể đáp ứng.

## 9. Quản lý cập nhật projection và sự kiện

Khi read model được cập nhật từ sự kiện, luồng dữ liệu cần bảo đảm projection có thể hội tụ đúng.

Một quy trình thường gặp:

1. Dịch vụ sở hữu dữ liệu ghi thay đổi vào nguồn có thẩm quyền.
2. Cùng giao dịch ghi một sự kiện vào outbox, hoặc dùng cơ chế đảm bảo sự kiện được phát sau khi commit.
3. Consumer đọc sự kiện và cập nhật projection.
4. Consumer ghi nhận vị trí hoặc version đã xử lý.
5. Read API phục vụ truy vấn từ projection và cung cấp metadata độ mới nếu cần.

Một số yêu cầu kỹ thuật quan trọng:

- **Idempotency:** xử lý lại cùng một sự kiện không làm dữ liệu bị cộng hoặc cập nhật sai lần thứ hai.
- **Thứ tự:** nếu các sự kiện của cùng một thực thể phải theo thứ tự, cần giữ hoặc kiểm tra version.
- **Tombstone:** xóa dữ liệu phải được biểu diễn để projection không vô tình tạo lại bản ghi từ sự kiện cũ.
- **Retry và dead-letter:** lỗi tạm thời được thử lại; lỗi không thể xử lý được đưa vào luồng điều tra.
- **Rebuild:** cần khả năng dựng lại projection từ nguồn hoặc log sự kiện khi logic projection thay đổi hoặc dữ liệu bị sai.
- **Schema evolution:** consumer phải xử lý phiên bản sự kiện theo chính sách tương thích đã thống nhất.

Ví dụ, nếu projection nhận version 12 rồi mới nhận version 11, nó không nên ghi đè trạng thái mới bằng dữ liệu cũ. Có thể kiểm tra version của sự kiện trước khi áp dụng, hoặc bảo đảm thứ tự xử lý theo khóa thực thể.

Nếu projection có phép tổng hợp tăng dần, việc xử lý trùng lặp cần được đặc biệt chú ý. Nhận sự kiện `OrderPaid` hai lần không được làm doanh thu tăng gấp đôi. Consumer có thể lưu event ID đã xử lý, hoặc thiết kế cập nhật có thể xác định kết quả từ trạng thái và version.

## 10. Theo dõi độ trễ và phát hiện mất đồng bộ

Không thể cam kết nhất quán có giới hạn nếu không đo được trạng thái của bản sao. Những chỉ số hữu ích gồm:

- Thời gian từ commit nguồn đến khi projection áp dụng thay đổi.
- Version hoặc log sequence number mới nhất của nguồn và của replica.
- Thời điểm sự kiện cuối cùng được xử lý.
- Số lượng thông điệp đang chờ và tuổi của thông điệp lâu nhất.
- Tỷ lệ lỗi, retry và thông điệp vào dead-letter.
- Thời gian chờ để đáp ứng read-your-writes.
- Tỷ lệ truy vấn phải fallback sang nguồn chính.

Cần phân biệt độ trễ đo được với thời điểm tạo bản ghi. Một projection có thể vừa cập nhật một số bản ghi mới nhưng vẫn còn bỏ sót một partition khác. Watermark cần phản ánh phạm vi mà nó thực sự bảo đảm, ví dụ theo partition, tenant hoặc nguồn dữ liệu.

Khi độ trễ vượt ngưỡng, hệ thống nên có hành vi rõ: cảnh báo vận hành, giới hạn truy vấn, chuyển một số yêu cầu quan trọng sang nguồn chính hoặc thông báo dữ liệu đang cũ. Không nên tiếp tục hiển thị nhãn “đã cập nhật” khi watermark không còn đáp ứng hợp đồng.

## 11. Kiểm thử yêu cầu nhất quán

Kiểm thử nên xác nhận hành vi mà bên sử dụng có thể quan sát, không chỉ kiểm tra consumer có gọi hàm cập nhật projection.

Một số tình huống cần kiểm tra:

1. **Đọc sau ghi:** sau khi lệnh ghi được xác nhận, truy vấn có đáp ứng read-your-writes nếu hợp đồng yêu cầu không?
2. **Độ trễ:** khi projection chậm, API trả dữ liệu cũ, chờ, fallback hay báo chưa sẵn sàng theo đúng hợp đồng?
3. **Monotonic reads:** một phiên đã quan sát version mới có thể nhận lại version cũ hơn không?
4. **Sự kiện lặp:** consumer xử lý lại cùng event có làm tăng số liệu hai lần không?
5. **Sai thứ tự:** sự kiện version cũ đến sau có ghi đè trạng thái mới không?
6. **Mất hoặc lỗi sự kiện:** có thể phát hiện, retry và tái tạo projection không?
7. **Xóa dữ liệu:** tombstone có được áp dụng đúng và không bị sự kiện cũ làm sống lại bản ghi không?
8. **Thay đổi schema:** consumer cũ và mới có xử lý được giai đoạn chuyển tiếp không?

Có thể dùng test fixture với các version có kiểm soát. Ví dụ, ghi version 21, giữ projection ở version 20 và xác nhận read API không tuyên bố dữ liệu đã đáp ứng yêu cầu `atLeastVersion=21`. Sau đó cập nhật projection lên 21 và xác nhận truy vấn trả về trạng thái mới.

Kiểm thử tích hợp nên chạy với replica hoặc broker thực trong môi trường phù hợp để xác nhận các giả định về đồng bộ. Unit test cho logic projection vẫn hữu ích, nhưng không đủ chứng minh luồng sao chép thực tế đáp ứng SLA.

## 12. Những sai lầm thường gặp

**Coi bản sao đọc là nguồn có thẩm quyền.** Bản sao được dẫn xuất từ nguồn. Nếu cần thay đổi trạng thái nghiệp vụ, hãy gửi lệnh đến thành phần sở hữu dữ liệu.

**Giả định read replica luôn mới nhất.** Replica có thể trễ. Hãy xác định yêu cầu độ mới và hành vi khi chưa đạt.

**Dùng nhất quán cuối cùng cho mọi quyết định.** Dashboard có thể chấp nhận dữ liệu cũ, nhưng xác nhận thanh toán hoặc giữ hàng cần kiểm tra trạng thái có thẩm quyền.

**Gọi dữ liệu là “real-time” mà không định nghĩa ngưỡng.** Hãy mô tả watermark, độ trễ tối đa hoặc hành vi khi vượt ngưỡng.

**Chỉ dùng sticky session để bảo đảm read-your-writes.** Session affinity không bảo đảm replica đã áp dụng commit vừa rồi. Cần version token, đọc nguồn chính hoặc cơ chế chờ đạt version.

**Không xử lý sự kiện trùng lặp và sai thứ tự.** Projection có thể sai dù từng sự kiện riêng lẻ hợp lệ. Cần idempotency, version và chiến lược rebuild.

**Tối ưu tải đọc nhưng bỏ qua chi phí vận hành.** Replica và projection thêm hạ tầng, giám sát, phục hồi và kiểm thử. Chỉ nên thêm khi lợi ích phù hợp với nhu cầu thực tế.

## Kết luận

Bản sao đọc giúp phân tán tải và tổ chức dữ liệu theo nhu cầu truy vấn, nhưng không tự bảo đảm dữ liệu mới nhất. Thiết kế tốt xác định rõ nguồn có thẩm quyền, mô tả mức nhất quán cho từng use case và quy định hành vi khi bản sao chưa theo kịp. Read-your-writes, monotonic reads, giới hạn độ cũ, version token, idempotency và giám sát watermark là những công cụ giúp biến yêu cầu nhất quán thành hợp đồng có thể kiểm chứng. Khi bên sử dụng biết dữ liệu đọc có thể cũ đến đâu và phải làm gì trong trường hợp đó, các thành phần có thể thay đổi cách sao chép và phục vụ truy vấn mà vẫn cộng tác đúng kỳ vọng.
