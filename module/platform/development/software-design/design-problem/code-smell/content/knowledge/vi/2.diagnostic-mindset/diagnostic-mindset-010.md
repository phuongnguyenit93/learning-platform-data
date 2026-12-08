# Ghi nhận điều chưa biết và điều kiện cần xác minh trước khi sửa

## Mục tiêu bài học

Trong chương **Tư duy chẩn đoán**, việc phát hiện **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** hoặc **Shotgun Surgery** mới là điểm khởi đầu. Code smell báo hiệu một cấu trúc *có thể* gây khó bảo trì; nó chưa chứng minh được nguyên nhân, mức độ rủi ro hoặc kỹ thuật refactoring phù hợp. Đặc biệt, khi mã liên quan đến trạng thái, tích hợp và quy tắc nghiệp vụ, một thay đổi trông nhỏ có thể làm khác hành vi quan sát được.

Sau bài này, bạn có thể:

- Phân biệt **điều đã biết**, **giả thuyết**, **giả định** và **điều chưa biết** trong quá trình đọc mã.
- Ghi nhận các câu hỏi mở theo dạng có thể kiểm chứng, kèm mức độ ảnh hưởng, nguồn bằng chứng và điều kiện hoàn tất.
- Thiết kế cách xác minh bằng mã nguồn, tài liệu nghiệp vụ, call site, test, log/trace và chỉ số bảo trì.
- Quyết định khi nào đủ bằng chứng để refactoring, khi nào nên thu hẹp phạm vi hoặc dừng một thay đổi có rủi ro cao.
- Giải thích vì sao cùng một code smell đôi khi cần các hướng xử lý khác nhau.

Đích đến không phải làm một biểu mẫu thật dài. Đích đến là **biến những điều ta chưa chắc thành câu hỏi rõ ràng và phép kiểm tra cụ thể**, để người sửa mã biết mình đang bảo vệ hợp đồng nào.

## 1. Vì sao phải ghi “chưa biết” một cách tường minh?

Xét phát biểu trong code review:

> “Lớp này quá lớn; tách xử lý hủy thuê bao thành một service riêng là an toàn vì chỉ chuyển code sang chỗ khác.”

Phát biểu trên chứa ít nhất ba điều chưa được chứng minh:

1. Những method nào của lớp thực sự thuộc cùng một trách nhiệm?
2. Những bên gọi, event consumer hoặc job nào đang dựa vào hành vi hủy thuê bao?
3. Chuyển code có làm thay đổi transaction, thứ tự tác động bên ngoài, retry hoặc quyền truy cập trạng thái không?

Nếu không viết các câu hỏi đó ra, nhóm dễ đi từ **một quan sát về cấu trúc** sang **một quyết định thiết kế** mà không có cầu nối bằng chứng.

Một sổ ghi nhận điều chưa biết có ích vì nó:

- Ngăn suy luận như “không tìm thấy caller” thành kết luận “không có ai dùng”.
- Giữ rõ ranh giới giữa kiến thức đã xác nhận và phỏng đoán cá nhân.
- Giúp ưu tiên kiểm tra điều có thể phá hợp đồng trước khi sửa phần dễ thấy.
- Làm cho lý do chọn hoặc bác bỏ một refactoring trở nên có thể review.
- Cho phép cập nhật nhận định khi bằng chứng mới xuất hiện, thay vì bảo vệ giả thuyết ban đầu.

### Bốn loại phát biểu cần phân biệt

| Loại | Ý nghĩa | Ví dụ trong chẩn đoán |
| --- | --- | --- |
| **Quan sát đã xác nhận** | Có thể trỏ đến dữ liệu, mã hoặc kết quả test cụ thể | “Hai handler hiện gọi cùng method `cancelSubscription`.” |
| **Giả thuyết** | Một lời giải thích hoặc dự đoán có thể đúng hoặc sai | “Hai handler này có thể dùng cùng chính sách hoàn tiền.” |
| **Giả định tạm thời** | Điều đang dựa vào để tiếp tục phân tích, chưa đủ bằng chứng | “Giả định job chỉ xử lý các thuê bao đã hết hạn.” |
| **Điều chưa biết** | Một câu hỏi quan trọng mà hiện chưa có lời giải chắc chắn | “Khi webhook hoàn tiền đến muộn, trạng thái cuối được quyết định ở đâu?” |

Một giả thuyết có chất lượng cần có **cách bác bỏ**. Ví dụ: “Nếu hủy bằng API và hủy do hết hạn có cùng quy tắc, thì với cùng trạng thái và thời điểm, cả hai cho cùng quyết định hoàn tiền”. Chỉ cần tìm được một ngoại lệ được nghiệp vụ xác nhận, giả thuyết “cùng chính sách” đã bị bác bỏ.

“Chưa biết” cũng không đồng nghĩa “có lỗi”. Đó là trạng thái kiến thức của người phân tích tại thời điểm hiện tại.

## 2. Chốt câu hỏi thay đổi trước khi nghiên cứu

Trước khi mở rộng tìm kiếm, viết ngắn gọn bối cảnh:

**Đề xuất đang xem xét là gì?** Ví dụ: “Đưa quy tắc hoàn tiền khi hủy thuê bao ra khỏi `SubscriptionManager` để giảm trách nhiệm của lớp và tránh sửa nhiều nơi khi chính sách đổi”.

**Hành vi nào phải được giữ?** Ví dụ: “Không phát sinh khoản hoàn tiền không hợp lệ; trạng thái thuê bao, quyền sử dụng và thông báo phải phản ánh kết quả nghiệp vụ đã được xác nhận”.

**Phạm vi kiểm chứng ban đầu là gì?** Ví dụ: “Hai đường gọi qua API và scheduled job, adapter thanh toán, repository thuê bao, sự kiện hủy và những consumer đã tìm thấy”.

Một phát biểu mục tiêu đủ cụ thể cho phép phân biệt:

- **Refactoring thuần túy:** thay cấu trúc bên trong nhưng giữ hợp đồng quan sát được.
- **Sửa bug:** chủ đích thay đổi hành vi sai đã xác nhận.
- **Thay đổi nghiệp vụ:** cập nhật quy tắc theo yêu cầu mới.
- **Thay đổi hợp đồng tích hợp:** API/event/schema có thể cần chuyển đổi phiên bản hoặc kế hoạch tương thích.

Bốn loại việc này có tiêu chí kiểm chứng khác nhau. Đừng gộp chúng dưới một mô tả mơ hồ như “clean up subscription code”.

## 3. Tìm điều chưa biết từ những nơi dễ bị bỏ sót

Hãy đặt câu hỏi theo các chiều sau. Đây là một **danh sách gợi ý để chọn lọc theo rủi ro**, không phải yêu cầu nghiên cứu mọi mục cho mọi hàm.

| Chiều kiểm tra | Câu hỏi mở điển hình | Vì sao ảnh hưởng đến quyết định sửa |
| --- | --- | --- |
| **Quy tắc nghiệp vụ** | Hủy ngay hay cuối kỳ? Có hoàn tiền theo tỷ lệ ngày không? | Hai khối code giống nhau có thể phục vụ quy tắc khác nhau |
| **Hợp đồng bên gọi** | Ai gọi; phụ thuộc kiểu trả về, mã lỗi, side effect nào? | Đổi thứ tự hoặc loại lỗi có thể phá caller |
| **Trạng thái và sở hữu** | Ai sở hữu `status`, quyền truy cập và thông tin thanh toán? | `Move Method` sai chỗ có thể khiến bất biến bị rải ra |
| **Giao dịch và đồng thời** | Có hai yêu cầu hủy cùng lúc? Cập nhật DB và gọi gateway có ràng buộc gì? | Tách logic có thể làm lộ race condition hoặc trạng thái nửa chừng |
| **Bất đồng bộ và retry** | Event được giao ít nhất một lần? Job có retry khi timeout? | Tăng nguy cơ gửi thông báo/hoàn tiền trùng |
| **Tương thích dữ liệu** | Có bản ghi cũ, null field, trạng thái kế thừa không? | Mã mới có thể chỉ chạy đúng trên dữ liệu mẫu mới |
| **Triển khai và vận hành** | Có consumer ở repo khác, feature flag hoặc phiên bản client cũ không? | Tìm kiếm trong một repo không cho toàn cảnh |
| **Test và khả năng quan sát** | Trường hợp lỗi nào chưa có test; log có đủ truy theo một yêu cầu không? | Chưa thể chứng minh hành vi được bảo toàn |

Các dấu hiệu code smell giúp tập trung câu hỏi:

- **Long Method:** những nhánh nào là quy tắc độc lập, nhánh nào buộc phải cùng transaction? Việc `Extract Function` có làm đổi thứ tự side effect không?
- **Large Class:** field nào được nhiều method cùng sửa; có nhóm bất biến riêng hay không? Ai có quyền tạo và cập nhật đối tượng?
- **Duplicate Code:** hai đoạn cùng cú pháp nhưng có cùng ý nghĩa, thời điểm áp dụng và cách xử lý ngoại lệ không?
- **Feature Envy:** quy tắc nên thuộc đối tượng nắm dữ liệu hay là orchestration giữa các hệ thống? Đối tượng được đề xuất có thực sự giữ bất biến không?
- **Shotgun Surgery:** những file nào thường sửa cùng nhau vì một quy tắc; sự phân tán đến từ duplicate policy, versioned contract hay đặc thù mỗi kênh?

Không cần kết luận “có smell” chỉ bằng số dòng, số method hoặc số file. Các chỉ số này giúp **chọn nơi điều tra**, chứ không thay thế ngữ cảnh.

## 4. Mẫu sổ ghi nhận điều chưa biết

Đặt bảng nhỏ trong issue, ticket hoặc mô tả pull request. Mỗi hàng nên trả lời được: **chúng ta chưa biết gì, ảnh hưởng ra sao, cần bằng chứng nào và khi nào coi là đã xác minh**.

| Trường | Cách ghi hữu ích |
| --- | --- |
| **ID / chủ đề** | U-01 – Điều kiện hoàn tiền khi hủy |
| **Câu hỏi cụ thể** | Khi hủy thuê bao năm giữa kỳ, trường hợp nào hoàn tiền một phần? |
| **Nhận định hiện tại** | Một nhánh code có gọi gateway; chưa thấy chính sách rõ ràng |
| **Tác động nếu hiểu sai** | Sai tiền, khiếu nại khách hàng, dữ liệu kế toán không khớp |
| **Bằng chứng cần thu** | Chính sách được phê duyệt, call sites, contract gateway, test hiện hành |
| **Điều kiện kết luận** | Có bảng quy tắc theo loại gói/thời điểm, người chịu trách nhiệm nghiệp vụ xác nhận và test đại diện |
| **Người theo dõi / trạng thái** | Người phụ trách; `OPEN`, `VERIFIED`, `REFUTED` hoặc `DEFERRED` |
| **Nguồn và thời điểm** | Đường dẫn code/commit, tài liệu phiên bản, test run, ngày kiểm tra |

### Viết câu hỏi có thể kiểm chứng

Câu hỏi yếu: “Code này có ổn không?”

Câu hỏi tốt: “Trong hai request hủy đồng thời có cùng subscription ID, hệ thống có thể gọi lệnh hoàn tiền hai lần không? Xác minh bằng kiểm tra idempotency key, ràng buộc lưu trữ và integration test có hai luồng cạnh tranh.”

Câu hỏi yếu: “Chắc không ai dùng event cũ nữa?”

Câu hỏi tốt: “Hiện có consumer nào nhận `SubscriptionCancelled` phiên bản 1? Xác minh từ registry/schema, cấu hình subscription ở các môi trường liên quan và thông tin từ các đội tích hợp; nếu không đủ dữ liệu, đánh dấu phạm vi chưa biết.”

**Mỗi câu hỏi mở nên có điểm dừng**: một hiện vật đủ sức xác nhận/bác bỏ, một người có thẩm quyền trả lời câu hỏi nghiệp vụ hoặc một lý do rõ ràng khiến nó chưa thể chốt.

## 5. Ví dụ xuyên suốt: tách xử lý hủy thuê bao

Giả sử đang xem đoạn TypeScript sau. Đây là **mã minh họa để phân tích**, không đại diện cho thiết kế triển khai đã hoàn chỉnh:

```ts
async function cancelSubscription(subscriptionId: string) {
  const subscription = await subscriptionRepo.get(subscriptionId);
  if (!subscription) throw new Error("SUBSCRIPTION_NOT_FOUND");

  if (subscription.status === "CANCELLED") {
    return { status: "CANCELLED" };
  }

  if (subscription.plan === "YEARLY") {
    await billingGateway.refundLastPayment(subscription.accountId);
  }

  subscription.status = "CANCELLED";
  await subscriptionRepo.save(subscription);
  await eventBus.publish({
    type: "SubscriptionCancelled",
    subscriptionId
  });

  return { status: "CANCELLED" };
}
```

Người review thấy logic thanh toán, cập nhật dữ liệu và phát sự kiện nằm trong một chỗ. Có thể có dấu hiệu một lớp đang ôm quá nhiều trách nhiệm. Nhưng **chưa thể khẳng định** chỉ cần trích xuất `RefundService` hoặc chuyển method sang `Subscription` là an toàn.

### Ghi các điều chưa biết quan trọng trước

| ID | Chưa biết / giả thuyết | Rủi ro nếu sai | Phương pháp xác minh | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| U-01 | Tất cả gói năm đều phải hoàn khoản thanh toán gần nhất? | Hoàn sai tiền; phá quy tắc hợp đồng | So chính sách hủy, hợp đồng và các ca kiểm thử nghiệp vụ | Có ma trận quy tắc được xác nhận cho từng trường hợp liên quan |
| U-02 | Gọi lại khi đã hủy có luôn được xem là thành công? | Caller nhận phản hồi khác mong đợi | Đọc API contract, call sites, test retry | Chốt được response và side effect khi gọi lặp |
| U-03 | Gateway hỗ trợ idempotency hoặc đối soát timeout thế nào? | Hoàn tiền hai lần khi retry | Đọc adapter/hợp đồng tích hợp và test failure | Xác minh được cơ chế khóa một thao tác hoàn tiền theo yêu cầu |
| U-04 | Hủy từ API và từ scheduled job có cùng ý nghĩa? | Gom nhầm hai chính sách khác nhau | Tìm caller, đọc input và quy tắc của từng luồng | Có bảng so sánh hành vi, nêu rõ điểm chung và ngoại lệ |
| U-05 | Khi `save()` hoặc `publish()` thất bại sau khi refund, hệ thống xử lý ra sao? | Thanh toán, DB và consumer không nhất quán | Kiểm tra transaction/outbox, retry, trace và failure test | Mô tả được cơ chế phục hồi cho mỗi điểm lỗi |
| U-06 | Ai đọc sự kiện `SubscriptionCancelled` và dùng field nào? | Phá consumer ngoài module | Tìm schema, consumer, cấu hình broker và chủ sở hữu tích hợp | Xác nhận được các hợp đồng cần giữ hoặc kế hoạch chuyển tiếp |

**Trạng thái ban đầu của cả sáu mục đều là `OPEN`.** Một method trông đơn giản không làm các câu hỏi này tự biến mất.

### Ví dụ cập nhật một hàng từ điều chưa biết thành kết luận có bằng chứng

Ban đầu:

```text
ID: U-04
Câu hỏi: Hủy từ API và scheduled job có cùng chính sách không?
Giả thuyết: Có, nên dùng chung một hàm refund.
Trạng thái: OPEN
```

Giả sử sau khi đọc tài liệu và hỏi người phụ trách nghiệp vụ, phát hiện:

- API có thể hủy theo yêu cầu của khách, tùy điều kiện được hoàn tiền.
- Job hủy khi thuê bao hết hạn không được tự động hoàn tiền.

Khi đó, **giả thuyết “cùng chính sách hoàn tiền” bị bác bỏ**. Có thể vẫn dùng chung các thao tác thuần túy như ghi nhận trạng thái hoặc tạo event, nhưng không thể gộp tất cả logic thành một quy tắc refund duy nhất.

Ghi lại kết luận như sau:

```text
ID: U-04
Trạng thái: REFUTED
Kết luận: Hai luồng khác chính sách hoàn tiền.
Bằng chứng: <đường dẫn tài liệu quy tắc và test tương ứng>
Hệ quả thiết kế: Giữ quyết định refund riêng theo ngữ cảnh;
                chỉ dùng chung cơ chế khi hợp đồng thực sự trùng.
```

Đây là **kết quả giả định để minh họa cách cập nhật bằng chứng**, không phải thông tin về một hệ thống có thật.

## 6. Xác minh bằng gì? Chọn bằng chứng đúng với câu hỏi

Không tồn tại một nguồn duy nhất luôn đáng tin nhất trong mọi trường hợp. Ví dụ, code hiện tại cho biết điều đang thực thi, nhưng không tự chứng minh đó là hành vi nghiệp vụ đúng. Tài liệu sản phẩm mô tả ý định, nhưng có thể không phản ánh bản triển khai. Test có thể khóa hành vi, nhưng cũng có thể chỉ khóa một lỗi lịch sử.

| Nguồn | Có thể trả lời tốt | Giới hạn cần ghi nhận |
| --- | --- | --- |
| **Đọc code và call sites** | Luồng gọi, điều kiện, mutation, contract đang được sử dụng trong repo | Bỏ sót tích hợp ngoài repo hoặc dynamic dispatch |
| **Yêu cầu nghiệp vụ và người chịu trách nhiệm** | Điều gì *nên* xảy ra theo quy tắc hiện hành | Phải xác nhận phiên bản, thời điểm hiệu lực và ngoại lệ |
| **Unit/characterization test** | Kết quả hiện có với các đầu vào cụ thể | Không tự chứng minh đúng với yêu cầu hoặc tình huống chưa được test |
| **Integration/contract test** | Hợp đồng adapter, cơ sở dữ liệu, message và failure path | Fake/stub có thể chưa mô phỏng đủ dịch vụ ngoài |
| **Trace, metrics và log** | Đường thực thi thực tế, tần suất, lỗi, retry, latency | Chỉ phản ánh mẫu quan sát được; không chứng minh không có caller khác |
| **Lịch sử commit/bug report** | Lý do thay đổi cũ, chỗ thường sửa cùng nhau, lỗi hồi quy | Nguyên nhân và chính sách có thể đã thay đổi theo thời gian |
| **Tài liệu tích hợp/schema** | Tên event, field, semantics và phiên bản tương thích | Phải so với producer/consumer đang chạy |

Khi tìm bằng chứng, ghi **nguồn cụ thể, phiên bản hoặc commit và thời điểm xác minh**. Một câu “đã xem test” không đủ để người review tái kiểm tra.

### Phép đo hỗ trợ điều tra

Một số chỉ số có ích khi chọn câu hỏi cần làm rõ:

- **Cyclomatic complexity/cognitive complexity:** số nhánh và mức khó theo dõi, để biết đường lỗi nào dễ bị bỏ sót.
- **Fan-in/fan-out:** số caller và dependency, giúp phát hiện phạm vi ảnh hưởng lớn.
- **Change coupling:** những file nào thường phải sửa chung khi một chính sách thay đổi.
- **Lịch sử lỗi hồi quy:** loại lỗi nào phát sinh quanh một chức năng khi sửa.
- **Test coverage theo đường hành vi:** có bảo vệ nhánh lỗi, retry, đồng thời và tích hợp không.

Chỉ số không tự đưa ra kết luận “nên tách”. Một hàm dài tính toán thuần túy có thể an toàn hơn một wrapper ngắn gọi ba hệ thống bên ngoài.

## 7. Biến điều chưa biết thành điều kiện kiểm chứng trước khi sửa

Một điều kiện tốt cần **quan sát được, có phạm vi và có kết quả đạt/không đạt**. So sánh:

| Phát biểu mơ hồ | Điều kiện kiểm chứng cụ thể hơn |
| --- | --- |
| “Giữ nguyên hành vi” | Với bảng trường hợp hủy đã được phê duyệt, API trước/sau trả cùng trạng thái, mã lỗi và side effect khi đây là refactoring thuần túy |
| “Không hoàn trùng” | Cùng một yêu cầu hủy được gửi lặp hoặc song song theo kịch bản đã định; gateway chỉ nhận một hiệu ứng hoàn tiền hợp lệ hoặc có cơ chế idempotency/đối soát được xác minh |
| “Không làm hỏng consumer” | Các contract test của event/schema hiện có vẫn đạt; consumer được xác nhận không mất field hay thay semantics nếu chưa có chuyển phiên bản |
| “Code dễ bảo trì hơn” | Thay đổi một quy tắc hoàn tiền đã chọn chỉ cần cập nhật policy ở nơi sở hữu, test liên quan vẫn đạt, không phải chỉnh các nhánh tương ứng ở nhiều nơi |
| “Tất cả test đều xanh” | Danh mục test bảo vệ cả success, business denial, retry, timeout, failure sau side effect và concurrency tương ứng với vùng ảnh hưởng |

Điều kiện kiểm chứng trước refactoring nên tách làm hai nhóm.

**Nhóm A – Điều kiện phải xác minh để quyết định thiết kế:** ai sở hữu quy tắc; những ngữ cảnh có cùng semantics hay không; những side effect nào có quan hệ thứ tự; caller hoặc consumer nào cần giữ hợp đồng.

**Nhóm B – Điều kiện phải đạt sau khi triển khai:** cùng tập hành vi đã chốt cho kết quả tương đương; integration/contract test không hồi quy; không thay trạng thái, event hoặc thời điểm xử lý ngoài ý định; chỉ số vận hành liên quan không xuất hiện sai lệch khi rollout theo quy trình của hệ thống.

Đừng đặt một “ngưỡng bao phủ 100%” tùy ý làm bằng chứng tuyệt đối. Đúng test cho đúng rủi ro có giá trị hơn một tỷ lệ đẹp nhưng bỏ qua failure path.

### Viết test theo Given – When – Then

Ví dụ với yêu cầu hủy lặp, sau khi đã xác nhận nghiệp vụ mong muốn idempotency:

```text
Given:
  Thuê bao có thể hủy và một yêu cầu hủy mang định danh X.
When:
  Hai lần xử lý yêu cầu X diễn ra đồng thời hoặc lần sau retry
  vì kết quả lần đầu chưa rõ.
Then:
  Không sinh hai khoản hoàn tiền cho cùng yêu cầu hợp lệ;
  trạng thái cuối nhất quán với kết quả gateway đã đối soát;
  response và event tuân theo hợp đồng đã xác nhận.
```

Test loại này cần mô phỏng đồng thời, retry hoặc đáp ứng từ adapter có kiểm soát. Một unit test gọi tuần tự hai lần thường **không đủ để chứng minh** tính đúng đắn khi hai luồng chạy song song.

Nếu chính sách idempotency chưa được xác nhận, ghi test này là **test dự kiến, đang chờ chốt điều kiện**, không coi nó đã bảo vệ hành vi chuẩn.

## 8. Phân loại mức độ cần làm rõ: blocker hay có thể theo dõi sau?

Không phải câu hỏi nào cũng đáng làm chậm một refactoring nhỏ. Hãy đánh giá hai yếu tố: **hậu quả nếu giả định sai** và **khả năng thay đổi chạm đến giả định ấy**.

| Mức | Tình huống | Cách xử lý hợp lý |
| --- | --- | --- |
| **Chặn quyết định** | Chưa rõ chính sách hoàn tiền, tính nhất quán DB–gateway hoặc hợp đồng public event đang định đổi | Dừng phần refactoring đụng đến ranh giới đó cho đến khi có bằng chứng hoặc thiết kế kiểm soát được rủi ro |
| **Cần xác minh trong phạm vi sửa** | Chưa rõ helper có side effect, caller nào cần giá trị trả về cũ | Đọc implementation/call sites, viết test bảo vệ rồi mới tách |
| **Theo dõi sau** | Chưa biết có nên đổi tên biến nội bộ, tối ưu một truy vấn ngoài vùng đang sửa | Ghi nhận và hoãn; không mở rộng phạm vi vô cớ |
| **Không liên quan** | Một câu hỏi về luồng khác không thể bị ảnh hưởng bởi thay đổi hiện tại | Ghi lý do loại khỏi phạm vi; không cần biến thành blocker |

Trường hợp chưa thể hỏi đúng người hay chạy integration test, vẫn có thể tiến hành một **bước nhỏ đã được chứng minh an toàn**, chẳng hạn tách hàm tính toán thuần túy có bộ test đầy đủ, miễn bước đó không đụng đến hợp đồng còn chưa rõ. Không “đánh dấu VERIFIED” chỉ vì cần hoàn thành tiến độ.

### Tiêu chí quyết định sửa hoặc chưa sửa

Có thể dùng một bảng quyết định ngắn:

| Câu hỏi | Nếu câu trả lời là “chưa” |
| --- | --- |
| Đã xác định hành vi dự kiến và bất biến quan trọng? | Chưa sửa logic nghiệp vụ |
| Đã xác nhận các caller/consumer có thể bị tác động? | Chưa thay hợp đồng ngoài hoặc schema |
| Đã hiểu quyền sở hữu trạng thái và failure path mà thay đổi đụng đến? | Chưa chuyển trách nhiệm chứa side effect |
| Có phép kiểm tra hoặc bằng chứng tương đương cho kết quả quan trọng? | Thu hẹp thay đổi, bổ sung test/quan sát |
| Đã phân biệt sửa bug với refactoring thuần túy? | Tách phạm vi và tiêu chí nghiệm thu |

Bảng này là công cụ suy nghĩ, không phải quy định tuyệt đối áp dụng máy móc cho mọi dòng code.

## 9. Gắn sổ điều chưa biết với lựa chọn refactoring

Sau khi chốt được thông tin, mới chọn cách sửa theo ranh giới thực tế.

### Long Method

Nếu một đoạn chỉ tính phí từ đầu vào và không có hiệu ứng phụ, có thể áp dụng `Extract Function`, đặt tên theo ý nghĩa nghiệp vụ và khóa kết quả bằng unit test. Nếu các câu lệnh cần chia sẻ transaction hoặc thứ tự rollback, phải kiểm chứng trước khi tách phần điều phối.

**Điều cần biết:** dữ liệu nào là input, biến nào được mutation, thứ tự side effect có quan trọng không.

### Large Class

Có thể `Extract Class` khi tìm thấy nhóm trách nhiệm có dữ liệu, bất biến và lifecycle tương đối độc lập. Một lớp mới chỉ chuyển các method mà vẫn phải truy cập toàn bộ private state qua nhiều getter có thể chưa làm trách nhiệm rõ hơn.

**Điều cần biết:** chủ sở hữu trạng thái, quy tắc thay đổi cùng nhau và bên gọi của từng nhóm method.

### Duplicate Code

Có thể `Extract Method`, tạo policy object hoặc module dùng chung nếu hai nơi thực sự có cùng hợp đồng nghiệp vụ. Hai đoạn trông giống nhau nhưng khác thời điểm hiệu lực, rounding hoặc failure semantics chưa phải là cùng một abstraction.

**Điều cần biết:** khác biệt có chủ đích và biến thể nghiệp vụ cần giữ.

### Feature Envy

`Move Method` có thể phù hợp nếu method chủ yếu quyết định dựa trên dữ liệu và bất biến của một đối tượng. Tránh đẩy lời gọi network hoặc quyền truy cập repository vào domain entity chỉ để “đưa code gần dữ liệu”.

**Điều cần biết:** ai có quyền bảo vệ quy tắc và việc chuyển logic có làm tăng phụ thuộc không.

### Shotgun Surgery

Khi mỗi lần đổi chính sách phải sửa nhiều file, cân nhắc một điểm quyết định tập trung. Trước khi gom, phải biết tất cả đường áp dụng quy tắc và các phiên bản API/event liên quan. Có khi giải pháp là chuẩn hóa hợp đồng hoặc thay đổi luồng cập nhật, không chỉ tạo một helper dùng chung.

**Điều cần biết:** nhóm file thường đổi chung vì cùng một chính sách hay vì những hợp đồng độc lập.

## 10. Quy trình thực hành trong một pull request

```mermaid
flowchart TD
    A["Nhận đề xuất sửa code smell"] --> B["Viết rõ thay đổi và hành vi phải giữ"]
    B --> C["Ghi quan sát, giả thuyết, điều chưa biết"]
    C --> D{"Điều chưa biết có thể làm sai hợp đồng quan trọng?"}
    D -- "Có" --> E["Thu bằng chứng, xác nhận quy tắc, thêm kiểm thử phù hợp"]
    E --> F{"Đã đủ điều kiện thiết kế?"}
    F -- "Chưa" --> G["Thu hẹp phạm vi hoặc tạm dừng phần rủi ro"]
    G --> C
    F -- "Rồi" --> H["Refactor từng bước"]
    D -- "Không" --> H
    H --> I["Kiểm tra hành vi, tích hợp, vùng ảnh hưởng"]
    I --> J["Cập nhật sổ điều chưa biết và quyết định cuối"]
```

Một cách làm thực tế:

1. **Khoanh đúng lý do sửa.** Chỉ ra smell quan sát được và khó khăn cụ thể: sửa quy tắc nào khiến nhiều nơi thay đổi, bug nào lặp lại, test nào quá khó viết.
2. **Tạo sổ câu hỏi ngắn.** Viết 3–7 câu hỏi ảnh hưởng trực tiếp đến quyết định thiết kế; mỗi câu hỏi có điều kiện kết luận.
3. **Xử lý câu hỏi rủi ro nhất trước.** Ưu tiên quy tắc nghiệp vụ, trạng thái bên ngoài, retry, đồng thời, public API và event contract.
4. **Ghi bằng chứng có thể tìm lại.** Dẫn đến test case, commit, contract hoặc tài liệu có phiên bản; phân biệt quan sát và suy diễn.
5. **Chọn bước refactoring nhỏ.** Thay một ranh giới trách nhiệm có đủ bằng chứng, giữ khả năng revert và đối chiếu trước/sau.
6. **Chạy phép kiểm tra liên quan.** Bảo vệ đầu ra, side effect, lỗi, lặp lại và consumer trong vùng ảnh hưởng.
7. **Cập nhật các mục mở.** Đánh dấu `VERIFIED` hoặc `REFUTED` khi có bằng chứng; mục `DEFERRED` cần lý do và giới hạn phạm vi.
8. **Mô tả quyết định trong PR.** Nói rõ đã thay gì, vì sao chọn ranh giới đó, test nào kiểm chứng và điều chưa rõ nào còn lại.

### Mẫu ghi chú có thể sao chép

```markdown
## Đề xuất
Smell quan sát: [Long Method/Large Class/Duplicate Code/...]
Khó khăn thực tế: [...]
Thay đổi dự kiến: [...]
Hành vi và hợp đồng phải giữ: [...]

## Những điều chưa biết
| ID | Câu hỏi | Rủi ro | Cách xác minh | Trạng thái |
| --- | --- | --- | --- | --- |
| U-01 | ... | ... | ... | OPEN |

## Điều kiện trước khi sửa
- [ ] Quy tắc nghiệp vụ liên quan đã được xác nhận.
- [ ] Caller/consumer và side effect bị tác động đã được xác định.
- [ ] Test hoặc bằng chứng khác đã bảo vệ các nhánh quan trọng.

## Điều kiện hoàn tất
- [ ] Hành vi được giữ đúng theo phạm vi refactoring đã chốt.
- [ ] Các test tương ứng chạy đạt và các hợp đồng tích hợp được kiểm chứng.
- [ ] Các mục OPEN còn lại có lý do và giới hạn phạm vi.

## Quyết định
Phương án: [...]
Cơ sở: [link đến bằng chứng]
Điều còn chưa chắc: [...]
```

## 11. Bài tập tự luyện

Một hệ thống có ba nơi tính “phí hủy”: nút hủy trong giao diện, job dọn tài khoản hết hạn và handler tiếp nhận webhook từ nhà cung cấp thanh toán. Các đoạn code tương tự nhau. Một đồng nghiệp đề xuất gom lại thành `CancellationFeeCalculator`.

**Hãy thử làm ba việc trước khi đề xuất code:**

1. Viết ít nhất **năm điều chưa biết** về chính sách phí, mốc thời gian, trạng thái và caller/consumer. Với mỗi điều, ghi rủi ro nếu đoán sai.
2. Chọn **hai mục chặn quyết định** và viết điều kiện kiểm chứng đủ cụ thể, bao gồm nguồn bằng chứng dự kiến.
3. Nêu trường hợp có thể gom chung phần tính toán và trường hợp phải giữ chính sách riêng, dù hai đoạn code giống nhau.

**Gợi ý đối chiếu:**

- Phí có áp dụng với hủy tự nguyện, hết hạn và webhook từ chối gia hạn theo cùng quy tắc không?
- Mốc thời gian xác định phí là lúc người dùng nhấn nút, lúc kỳ thanh toán kết thúc hay lúc webhook được nhận?
- Nếu webhook được gửi lặp hoặc đến sai thứ tự, việc tính phí có bị lặp không?
- Có consumer nào dựa vào phí đã ghi trong hóa đơn cũ không? Giá trị đã chốt có được phép tính lại?
- Chính sách mới áp dụng cho tài khoản hiện có và các giao dịch lịch sử thế nào?

Nếu kiểm chứng cho thấy ba luồng dùng cùng hàm toán học nhưng khác chính sách chọn thời điểm và dữ liệu đầu vào, có thể tách **phần tính thuần túy** dùng chung trong khi giữ **quyết định áp dụng** ở từng ngữ cảnh. Nếu quy tắc thật sự đồng nhất, có thể tập trung policy cùng test hợp đồng. Không chọn phương án chỉ vì số dòng code giảm.

## Kết luận

Tư duy chẩn đoán tốt không cần đoán đúng ngay lần đầu. Nó cần **ghi rõ điều chưa biết, nêu tác động nếu đoán sai, xác định bằng chứng cần tìm và đặt điều kiện kiểm chứng trước khi sửa**. Nhờ vậy, việc xử lý Long Method, Large Class, Duplicate Code, Feature Envy hay Shotgun Surgery dựa trên trách nhiệm và hợp đồng thật của hệ thống. Refactoring thành công được nhận biết bằng **hành vi được bảo toàn và việc thay đổi sau này trở nên rõ ràng, an toàn hơn**, không chỉ bằng cấu trúc trông gọn hơn.
