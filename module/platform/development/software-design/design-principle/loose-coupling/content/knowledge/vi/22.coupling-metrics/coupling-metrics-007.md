# Đo số nhóm, bước phối hợp và bản phát hành cho một thay đổi

Một thay đổi phần mềm có thể chỉ cần sửa một module và phát hành độc lập, hoặc có thể kéo theo nhiều nhóm, nhiều quyết định liên nhóm và một đợt phát hành phải đồng bộ. Sự khác biệt này cho biết các thành phần có đang giữ được quyền thay đổi độc lập hay không. Khi một thay đổi nhỏ liên tục cần nhiều nhóm cùng tham gia, nhiều lần bàn giao và nhiều bản phát hành có thứ tự phụ thuộc, đó là dấu hiệu cần xem lại ranh giới cộng tác.

Để đánh giá mức liên kết trong thực tế, có thể đo ba đại lượng cho từng thay đổi: **số nhóm chịu trách nhiệm**, **số bước phối hợp liên nhóm** và **số đơn vị phát hành cần triển khai**. Những con số này không tự kết luận kiến trúc tốt hay xấu. Chúng cung cấp bằng chứng để tìm nơi có chi phí phối hợp cao, so sánh trước và sau một cải tiến ranh giới, và quyết định nên thay đổi hợp đồng, ownership hay cách phát hành.

Bài học này hướng dẫn định nghĩa đơn vị đo, ghi nhận dữ liệu nhất quán, đọc kết quả theo loại thay đổi và tránh biến metric thành mục tiêu khiến các nhóm né tránh cộng tác cần thiết.

## 1. Vì sao cần đo chi phí phối hợp?

Một kiến trúc có thể trông tách biệt trên sơ đồ nhưng vẫn liên kết chặt trong quy trình thay đổi. Ví dụ, ba service chạy độc lập nhưng cùng dùng một thư viện chứa DTO nghiệp vụ. Khi thêm một trường bắt buộc vào DTO, ba nhóm phải sửa code, thống nhất version, chạy kiểm thử tích hợp và phát hành theo thứ tự. Sự phụ thuộc nằm trong hợp đồng và vòng đời phát hành, không chỉ trong lời gọi giữa các service.

Các biểu hiện thường gặp:

- Một thay đổi nhỏ cần nhiều nhóm đồng ý về API hoặc schema.
- Nhóm thực hiện phải chờ owner của module khác sửa hoặc review.
- Các nhóm cần tạo một cuộc họp hoặc chuỗi phê duyệt để thống nhất thứ tự triển khai.
- Một thư viện dùng chung phải phát hành trước, sau đó nhiều consumer mới được nâng cấp.
- Nhiều service phải triển khai trong cùng một cửa sổ vì phiên bản cũ và mới không tương thích.
- Rollback một service buộc phải rollback các service khác.
- Một thay đổi không thể bật cho người dùng cho đến khi mọi nhóm hoàn thành.

Đo lường giúp trả lời các câu hỏi thực tế:

1. Một thay đổi điển hình cần bao nhiêu nhóm?
2. Có bao nhiêu hành động phối hợp liên nhóm trước khi thay đổi hoàn tất?
3. Có bao nhiêu đơn vị production phải phát hành để cung cấp một kết quả?
4. Những lần bàn giao hoặc cửa sổ phát hành nào tạo ra thời gian chờ?
5. Sau khi thay đổi hợp đồng hoặc ownership, chi phí phối hợp có giảm không?

## 2. Xác định đơn vị đo: một thay đổi có một kết quả

Trước khi đếm, hãy xác định một đơn vị thay đổi (change item) đủ rõ. Một đơn vị đo nên đại diện cho một kết quả có thể mô tả bằng câu đơn giản, chẳng hạn:

- Cho phép người mua chọn khung giờ giao hàng.
- Thêm phương thức thanh toán mới.
- Hiển thị trạng thái hoàn tiền trong trang đơn hàng.
- Thay đổi hợp đồng event khi đơn hàng được xác nhận.

Không nên gom một chương trình lớn gồm nhiều kết quả độc lập thành một change item. Nếu gom quá rộng, số nhóm và số bản phát hành sẽ tăng chỉ vì phạm vi công việc lớn. Ngược lại, không nên chia một thay đổi phụ thuộc thành nhiều ticket nhỏ để làm metric trông thấp hơn.

Một change item nên có:

- Mã định danh duy nhất.
- Kết quả người dùng hoặc hệ thống cần đạt.
- Phạm vi chức năng và mức độ rủi ro.
- Các component/service bị thay đổi hoặc cần hành động.
- Owner của từng component.
- Ngày bắt đầu, ngày hoàn tất và thời gian chờ liên nhóm.
- Các bước phối hợp, quyết định và phê duyệt.
- Các lần deploy/release cần thiết và thứ tự phụ thuộc.

Nếu scope thay đổi giữa chừng, ghi nhận thay đổi phạm vi. Khi một change item tách thành hai kết quả độc lập, có thể tạo hai mã mới và giữ liên kết với yêu cầu ban đầu để không mất lịch sử.

## 3. Đo số nhóm chịu trách nhiệm

Số nhóm (team count) là số nhóm có trách nhiệm thực hiện thay đổi hoặc phải thực hiện một hành động cần thiết để thay đổi hoàn tất. Đếm theo ownership thực tế của component, service hoặc hợp đồng.

Ví dụ, một thay đổi liên quan đến checkout, shipping và notification có thể cần ba nhóm:

| Nhóm | Trách nhiệm trong thay đổi |
| --- | --- |
| Checkout | Thu thập lựa chọn giao hàng và lưu lựa chọn vào đơn |
| Shipping | Tính thời gian giao dự kiến và cung cấp dữ liệu |
| Notification | Hiển thị hoặc gửi thông tin giao hàng mới |

Khi đó:

\[
T(c) = \left|\text{các nhóm có trách nhiệm duy nhất trong thay đổi } c\right|
\]

Chỉ đếm một nhóm một lần dù nhóm đó tham gia nhiều cuộc họp hoặc sửa nhiều component. Một người thuộc hai nhóm chính thức thì cần xác định nhóm chịu trách nhiệm cho phần việc; không đếm theo số cá nhân.

### Ai được tính là một nhóm tham gia?

Tính nhóm khi có ít nhất một trong các điều kiện:

- Nhóm phải sửa code, cấu hình, schema hoặc tài liệu hợp đồng để thay đổi hoạt động.
- Nhóm phải đưa ra quyết định kỹ thuật hoặc nghiệp vụ mà không thể hoàn tất nếu thiếu quyết định đó.
- Nhóm phải thực hiện migration, kiểm thử, deploy hoặc vận hành bắt buộc.
- Nhóm phải xác nhận tương thích hoặc phê duyệt một thay đổi có ảnh hưởng tới component họ sở hữu.

Không tự động tính một nhóm chỉ vì:

- Thành viên nhóm được thêm vào email hoặc kênh chat để biết thông tin.
- Một reviewer xem xét thay đổi nhưng không có trách nhiệm quyết định hoặc hành động bắt buộc.
- Nhóm cung cấp tư vấn không ràng buộc và công việc vẫn có thể hoàn tất nếu không cần họ.

Nếu một nhóm chỉ cần được thông báo, ghi nhận đó là stakeholder được thông báo, không tính vào team count. Phân biệt người nhận thông tin với người có quyền quyết định giúp metric phản ánh chi phí phối hợp thực.

## 4. Đo số bước phối hợp liên nhóm

Một bước phối hợp là một hành động có mục đích, cần sự tham gia hoặc phản hồi của một nhóm khác để giải quyết một phụ thuộc. Ví dụ:

- Thống nhất contract request/response.
- Chốt owner cho một trường dữ liệu.
- Phê duyệt schema event.
- Cung cấp môi trường hoặc test data dùng chung.
- Xác nhận consumer tương thích với version mới.
- Thống nhất thứ tự migration và deploy.
- Nhận xác nhận từ nhóm vận hành trước khi bật tính năng.

Ký hiệu:

\[
C(c) = \text{số bước phối hợp liên nhóm được ghi nhận cho thay đổi } c
\]

Để đếm nhất quán, mỗi bước cần có một kết quả cụ thể: quyết định đã chốt, hợp đồng đã duyệt, môi trường đã cấp hoặc consumer đã xác nhận. Không đếm từng tin nhắn, comment hay lần nhắc lại trong chat. Một cuộc thảo luận kéo dài có thể là một bước nếu chỉ giải quyết một quyết định; nếu nó tạo ra ba quyết định độc lập ở ba ranh giới, ghi ba bước.

### Phân biệt bước phối hợp và bàn giao

Một bước phối hợp có thể không làm thay đổi owner. Ví dụ, hai nhóm cùng thống nhất một schema. Bàn giao (handoff) là trường hợp công việc hoặc quyền quyết định chuyển từ nhóm này sang nhóm khác và cần bên nhận tiếp tục hành động.

Có thể ghi thêm:

\[
H(c) = \text{số lần bàn giao trách nhiệm giữa các nhóm}
\]

Không bắt buộc phải dùng H nếu tổ chức chưa có dữ liệu đáng tin cậy. Khi dùng, định nghĩa rõ một lần bàn giao bắt đầu và kết thúc ở đâu. Đếm bước phối hợp và bàn giao riêng giúp phân biệt số quyết định cần thống nhất với số lần công việc bị chuyển qua lại.

Ví dụ:

| Sự kiện | Bước phối hợp C | Bàn giao H |
| --- | ---: | ---: |
| Checkout và Shipping thống nhất schema | 1 | 0 |
| Checkout gửi yêu cầu, chờ Shipping bổ sung endpoint | 1 | 1 |
| Hai nhóm xác nhận contract test | 1 | 0 |
| Shipping chuyển migration cho nhóm Data vận hành | 1 | 1 |

### Quy tắc ghi nhận

Để tránh đếm tùy ý:

1. Mỗi bước có mã change item, nhóm yêu cầu, nhóm phản hồi và kết quả.
2. Chỉ ghi một lần cho một quyết định hoặc hành động độc lập.
3. Nếu quyết định bị mở lại do yêu cầu thay đổi, ghi bước mới và lý do.
4. Nếu cùng một bước cần nhiều cuộc họp nhưng không tạo thêm quyết định, không tăng số bước chỉ vì số cuộc họp.
5. Nếu một quyết định được hoàn thành bất đồng bộ qua ticket, vẫn tính là một bước khi cần hành động của nhóm khác.

## 5. Đo số bản phát hành cần thiết

Số bản phát hành (release count) cho một thay đổi là số đơn vị triển khai production có version hoặc artifact riêng cần được đưa vào môi trường để kết quả mong muốn hoạt động. Đơn vị có thể là service, ứng dụng, thư viện hoặc component có vòng đời deploy độc lập.

\[
R(c) = \text{số đơn vị production cần phát hành cho thay đổi } c
\]

Ví dụ, một thay đổi cần nâng thư viện shared-contracts, rồi triển khai orders-service và shipping-service. Nếu mỗi đơn vị được phát hành riêng, có ba release units cần ghi nhận.

Cần thống nhất cách đếm trong tổ chức:

- Nếu một lần rollout triển khai ba service độc lập, R là 3 release units.
- Nếu cả ba service được đóng gói và phát hành như một artifact duy nhất, R là 1.
- Nếu một service cần deploy lại hai lần trong cùng change item, ghi hai deployment events và chú thích lý do.
- Nếu thư viện được publish nhưng consumer không cần nâng để hoàn tất kết quả, không tính consumer đó là release bắt buộc.

### Phân biệt release unit, deployment event và release window

Các khái niệm này thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Cách ghi nhận |
| --- | --- | --- |
| Release unit | Service, library hoặc artifact có version riêng | Đếm số đơn vị cần phát hành |
| Deployment event | Một lần triển khai version vào môi trường | Ghi từng lần deploy production |
| Release window | Khoảng thời gian hoặc đợt triển khai phải phối hợp | Đếm số cửa sổ cần đồng bộ |
| Feature activation | Thời điểm bật hành vi cho người dùng qua flag/config | Ghi riêng, không cộng nhầm vào deployment |

Một thay đổi có thể có R = 3 release units nhưng chỉ cần một release window nếu ba service được triển khai trong cùng một đợt. Ngược lại, nó có thể có ba release windows nếu từng service phải chờ cửa sổ của nhóm khác. Ghi cả hai giúp thấy được mức phụ thuộc kỹ thuật và gánh nặng đồng bộ lịch.

### Vì sao phải phân biệt deploy và release?

Trong mô hình continuous delivery, code có thể được deploy trước nhưng chỉ được bật sau bằng feature flag. Điều đó cho phép các nhóm triển khai theo nhịp riêng, kiểm tra khả năng tương thích rồi mới kích hoạt kết quả người dùng.

Ví dụ:

1. Deploy consumer có khả năng đọc cả event cũ và mới.
2. Deploy producer bắt đầu phát event mới.
3. Quan sát consumer xử lý thành công.
4. Bật feature flag cho một nhóm người dùng.

Đây là nhiều deployment events nhưng có thể chỉ một activation. Nếu chỉ đếm số lần bật tính năng, ta bỏ qua công việc triển khai; nếu gộp tất cả vào một con số, ta không thấy khả năng tách deploy khỏi activation.

## 6. Ghi nhận thời gian chờ và phụ thuộc phát hành

Ba số lượng T, C và R cho biết quy mô phối hợp, nhưng không cho biết nhóm phải chờ bao lâu. Một thay đổi có ba nhóm nhưng các nhóm làm việc song song có thể hoàn thành nhanh hơn một thay đổi chỉ có hai nhóm nhưng phải chờ một quyết định trong nhiều ngày.

Nên ghi thêm:

- Thời gian từ lúc yêu cầu phối hợp được tạo đến khi có phản hồi đủ dùng.
- Thời gian chờ vì nhóm khác chưa hoàn thành.
- Thời gian từ lúc mọi component sẵn sàng đến lúc có thể phát hành.
- Số lần phải dời lịch vì một dependency chưa tương thích.
- Số lần rollback hoặc deploy lại do thứ tự phát hành.

Có thể tính coordination waiting time:

\[
W(c) = \sum \text{thời lượng chờ có thể quy cho phụ thuộc liên nhóm}
\]

Nếu hai phụ thuộc chờ song song, không nên cộng toàn bộ thời lượng rồi gọi đó là thời gian lịch (calendar time). Hãy giữ hai số riêng:

- **Tổng thời gian chờ cộng dồn:** tổng thời lượng của từng khoảng chờ.
- **Thời gian chờ trên đường găng:** phần chờ thực sự kéo dài thời điểm hoàn tất.

Ví dụ, nhóm A chờ 2 ngày và nhóm B chờ 2 ngày cùng lúc. Tổng waiting time cộng dồn là 4 ngày, nhưng thời gian lịch bị kéo dài có thể chỉ là 2 ngày. Ghi rõ loại thời gian để không so sánh sai.

## 7. Một hồ sơ đo lường cho mỗi change item

Không cần một hệ thống đo lường phức tạp ngay từ đầu. Có thể bắt đầu bằng một record thống nhất trong issue tracker hoặc release record:

~~~json
{
  "changeId": "CHG-2048",
  "outcome": "Cho phép chọn khung giờ giao hàng",
  "size": "medium",
  "risk": "normal",
  "teams": [
    "checkout",
    "shipping",
    "notification"
  ],
  "coordinationSteps": [
    "Thống nhất event contract",
    "Xác nhận consumer compatibility",
    "Chuẩn bị test data",
    "Chốt thứ tự rollout",
    "Xác nhận activation"
  ],
  "releaseUnits": [
    "shared-contracts",
    "checkout-service",
    "shipping-service",
    "notification-service"
  ],
  "releaseWindows": 2,
  "deploymentEvents": 4,
  "coordinationWaitHours": 18,
  "synchronizedReleaseRequired": true
}
~~~

Đây là dữ liệu minh họa. Tên trường và cách lưu có thể điều chỉnh theo issue tracker, nhưng định nghĩa cần được giữ nhất quán qua các nhóm và các giai đoạn đo.

Một bảng ghi sự kiện chi tiết hơn có thể gồm:

| Change ID | Ngày | Nhóm yêu cầu | Nhóm phản hồi | Bước | Kết quả | Thời gian chờ |
| --- | --- | --- | --- | --- | --- | ---: |
| CHG-2048 | 05/06 | Checkout | Shipping | Contract schema | Đã thống nhất | 6 giờ |
| CHG-2048 | 06/06 | Shipping | Notification | Consumer compatibility | Đã xác nhận | 4 giờ |
| CHG-2048 | 07/06 | Checkout | Release Ops | Rollout sequence | Đã chốt | 8 giờ |

Mỗi bước nên có liên kết tới ticket, pull request hoặc quyết định liên quan để có thể kiểm tra lại. Tránh yêu cầu developer ghi chép thủ công quá nhiều; tận dụng dữ liệu từ issue tracker, repository, CI/CD và release tooling khi có thể.

## 8. Ví dụ đo một thay đổi từ đầu đến cuối

Giả sử sản phẩm cần hiển thị thời gian giao dự kiến trên trang xác nhận đơn hàng. Phiên bản đầu tiên của thiết kế yêu cầu ba nhóm:

- Checkout thay đổi response và lưu thêm dữ liệu.
- Shipping bổ sung API cung cấp ETA.
- Notification cập nhật nội dung xác nhận.

Các nhóm cần thống nhất schema, mapping dữ liệu, cách xử lý ETA chưa có, test contract, thứ tự deploy và thời điểm bật tính năng.

### Trước khi cải thiện ranh giới

| Đại lượng | Giá trị | Giải thích |
| --- | ---: | --- |
| Nhóm T | 3 | Checkout, Shipping, Notification |
| Bước phối hợp C | 6 | Schema, semantics, fallback, test, rollout, activation |
| Release units R | 3 | Checkout, Shipping, Notification |
| Release windows | 2 | Một đợt cho provider và một đợt cho consumer |
| Tổng thời gian chờ | 18 giờ | Các khoảng chờ được ghi nhận |
| Cần đồng bộ release | Có | Consumer cũ không đọc được payload mới |

### Sau khi cải thiện ranh giới

Nhóm thống nhất một event contract tương thích ngược do Shipping sở hữu. Checkout dùng adapter để ánh xạ event sang mô hình nội bộ. Notification đã có consumer cho event hiện tại và không cần sửa code; trường ETA mới là optional, consumer cũ bỏ qua được. Hai nhóm Checkout và Shipping có thể deploy theo thứ tự an toàn, sau đó bật tính năng bằng flag.

| Đại lượng | Trước | Sau |
| --- | ---: | ---: |
| Nhóm T | 3 | 2 |
| Bước phối hợp C | 6 | 3 |
| Release units R | 3 | 2 |
| Release windows | 2 | 1 |
| Tổng thời gian chờ | 18 giờ | 5 giờ |
| Cần đồng bộ release | Có | Không |

Các số liệu sau cải tiến là ví dụ minh họa, không phải mức giảm mặc định. Điều quan trọng là cùng một kết quả sản phẩm đã cần ít nhóm và ít bước phối hợp hơn vì contract tương thích và ownership rõ. Nhóm vẫn kiểm thử consumer và theo dõi event; chi phí đó được quản lý trong hợp đồng thay vì yêu cầu ba nhóm cùng sửa và phát hành.

## 9. Tổng hợp metric qua nhiều thay đổi

Một change item riêng lẻ có thể bất thường. Hãy quan sát một tập hợp thay đổi đủ đa dạng và phân loại theo loại công việc.

Các thống kê hữu ích:

| Metric tổng hợp | Cách tính | Điều cần biết |
| --- | --- | --- |
| Median team count | Trung vị T trên các change item | Quy mô phối hợp điển hình |
| P75 coordination steps | Phân vị 75 của C | Mức phối hợp ở nhóm thay đổi phức tạp hơn |
| Median release units | Trung vị R | Số artifact cần triển khai điển hình |
| Cross-team change rate | Tỷ lệ thay đổi có T lớn hơn 1 | Mức phổ biến của phụ thuộc liên nhóm |
| Synchronized release rate | Tỷ lệ thay đổi cần release window đồng bộ | Mức phụ thuộc lịch phát hành |
| Median coordination wait | Trung vị thời gian chờ liên nhóm | Thời gian mất do phụ thuộc |

Công thức cho cross-team change rate:

\[
X = \frac{\text{số change item có } T(c) > 1}
         {\text{tổng số change item}} \times 100\%
\]

Tỷ lệ thay đổi cần đồng bộ phát hành:

\[
S = \frac{\text{số change item có synchronized release}}
         {\text{tổng số change item}} \times 100\%
\]

Nên dùng median và phân vị bên cạnh average. Một chương trình migration lớn có thể kéo average tăng mạnh dù phần lớn thay đổi nhỏ vẫn độc lập. P75 giúp thấy phần đuôi phân phối và các thay đổi có chi phí phối hợp cao.

~~~mermaid
flowchart LR
    A[Change items] --> B[Record teams T]
    A --> C[Record coordination steps C]
    A --> D[Record release units R]
    A --> E[Record wait time W]
    B --> F[Aggregate by change type and size]
    C --> F
    D --> F
    E --> F
    F --> G[Median, P75 and trend]
    G --> H[Review coupling hotspots]
~~~

## 10. So sánh công bằng giữa các loại thay đổi

Không phải thay đổi nào cũng nên cần một nhóm. Một thay đổi liên quan tới thanh toán, dữ liệu cá nhân hoặc migration có thể cần nhiều nhóm và phê duyệt vì yêu cầu rủi ro. Một thay đổi sửa text trên trang có thể chỉ cần một nhóm.

Để so sánh có ý nghĩa, hãy phân loại change item:

- Kích thước: nhỏ, vừa, lớn.
- Rủi ro: bình thường, cao, cần kiểm soát đặc biệt.
- Loại: tính năng mới, sửa lỗi, migration, thay đổi contract, nâng thư viện, security fix.
- Phạm vi: một service, nhiều service trong một bounded context, nhiều bounded context.
- Kiểu phát hành: deploy độc lập, release train, migration có thứ tự, feature flag.

So sánh các thay đổi cùng nhóm trước. Nếu nhóm thay đổi bảo mật có team count cao hơn, đó không tự động là vấn đề kiến trúc. Cần xem các nhóm tham gia có thực sự cần thiết và thời gian chờ có thể giảm bằng hợp đồng hoặc ownership tốt hơn không.

Không nên chuẩn hóa bằng cách chia T, C hoặc R cho số story point rồi xem đó là điểm liên kết tuyệt đối. Story point không phải đơn vị đo chung giữa các nhóm. Nếu dùng size category, hãy mô tả tiêu chí phân loại và giữ ổn định qua kỳ đo.

## 11. Đọc metric để tìm điểm nghẽn

Khi một thay đổi có nhiều nhóm, hãy tìm nguyên nhân cụ thể:

### Nhiều nhóm nhưng ít bước phối hợp

Có thể các nhóm sở hữu những component khác nhau nhưng có API ổn định và làm việc song song. Team count cao không nhất thiết đồng nghĩa coupling cao nếu không cần đồng bộ quyết định và phát hành.

### Ít nhóm nhưng nhiều bước phối hợp

Có thể một nhóm có nhiều subteam hoặc nhiều owner nội bộ, hoặc hợp đồng kỹ thuật quá phức tạp. Kiểm tra việc bàn giao, approval và chờ quyết định trong cùng tổ chức.

### Nhiều release units nhưng ít release windows

Các service được triển khai riêng nhưng có thể rollout trong một đợt có điều phối nhẹ. Cần xem việc đồng bộ đó là yêu cầu thật hay chỉ là thói quen.

### Ít release units nhưng cần đồng bộ chặt

Một artifact duy nhất có thể gom nhiều module hoặc nhiều nhóm. Release count thấp không chứng minh coupling thấp. Xem thêm team count, bước phối hợp, phạm vi thay đổi và khả năng rollback độc lập.

### Thời gian chờ cao dù số bước thấp

Một approval hoặc một dependency có thể giữ đường găng nhiều ngày. Tập trung vào thời gian phản hồi, quyền quyết định và mức độ sẵn sàng của consumer.

## 12. Liên hệ metric với các quyết định thiết kế

Metric chỉ có ích khi dẫn đến câu hỏi thiết kế có thể hành động:

| Dấu hiệu đo lường | Câu hỏi thiết kế | Hướng cải thiện có thể xem xét |
| --- | --- | --- |
| Nhiều nhóm sửa cùng DTO | Có đang chia sẻ domain model giữa các bounded context? | Mô hình nội bộ riêng và adapter mapping |
| Nhiều bước duyệt schema | Ai sở hữu contract và ai là consumer? | Ownership rõ, versioning và contract test |
| Nhiều release windows | Consumer có đọc được cả payload cũ và mới không? | Backward compatibility, expand-contract |
| Thư viện cần nhiều consumer nâng cùng lúc | Thư viện có gom nhiều lý do thay đổi không? | Tách module, API nhỏ và version độc lập |
| Nhiều handoff | Trách nhiệm có bị chia qua nhiều nhóm? | Làm rõ ownership hoặc gom năng lực liên quan |
| Chờ lâu để được cấp test environment | Có thể tự phục vụ môi trường và test data không? | Automation, ephemeral environment và contract test |
| Rollback một service kéo theo nhiều service | Các hợp đồng có tương thích trong giai đoạn chuyển tiếp? | Deploy độc lập, feature flag và expand-contract |

Không phải mọi vấn đề đều cần tách service. Đôi khi giải pháp tốt hơn là thay đổi API, đưa port về phía consumer, giảm số quyết định phải phê duyệt hoặc làm cho việc deploy độc lập an toàn hơn.

## 13. Cách giảm số nhóm và bước phối hợp không cần thiết

Một số hướng cải thiện thường gặp:

### Làm rõ ownership của hợp đồng

Mỗi API, event schema hoặc shared library cần có owner. Consumer biết nơi đề xuất thay đổi và quy trình tương thích. Owner không có nghĩa một nhóm có quyền tùy ý áp đặt semantics lên các nhóm khác; hợp đồng cần phản ánh nhu cầu producer và consumer.

### Giữ mô hình nội bộ riêng

Không để một DTO dùng chung trở thành mô hình miền cho nhiều dịch vụ. Dùng adapter để ánh xạ dữ liệu bên ngoài sang mô hình mà từng service sở hữu.

### Dùng contract tương thích ngược

Thêm trường optional, giữ API cũ trong thời gian migration, hỗ trợ consumer cũ và dùng expand-contract để các nhóm nâng theo nhịp riêng.

### Đưa dependency qua port

Application core phụ thuộc vào interface ổn định. Adapter triển khai port ở ranh giới. Nhóm có thể thay HTTP client, database hoặc SDK mà không buộc logic nghiệp vụ thay đổi.

### Tự động hóa bước kiểm tra

Contract test, schema compatibility check, CI và môi trường test tự phục vụ giúp giảm các bước phối hợp thủ công.

### Tách deploy khỏi activation

Deploy code tương thích trước, sau đó bật bằng feature flag khi consumer và provider đã sẵn sàng. Cách này giảm yêu cầu mọi nhóm phải triển khai cùng lúc, nhưng cần quản lý vòng đời flag và khả năng rollback.

## 14. Không dùng metric để xếp hạng hoặc gây hành vi đối phó

Nếu đặt mục tiêu “mỗi thay đổi chỉ được có một nhóm” hoặc “không quá hai release units”, các nhóm có thể:

- Chia ticket hoặc change item để làm số đo thấp hơn.
- Không ghi nhận bước phối hợp thực tế.
- Né tránh dependency cần thiết hoặc trì hoãn việc tham gia của nhóm khác.
- Gom nhiều service vào một artifact để giảm release count nhưng tăng coupling triển khai.
- Tránh thay đổi quan trọng vì biết rằng nó sẽ làm metric xấu.

Metric nên được dùng để tìm nơi có chi phí không cần thiết và đánh giá xu hướng của hệ thống, không dùng để đánh giá hiệu suất cá nhân hay xếp hạng nhóm. Một thay đổi cần ba nhóm vì yêu cầu pháp lý hoặc an toàn có thể là thiết kế đúng.

Khi metric tăng, hãy xem hồ sơ change item và hỏi nguyên nhân. Không kết luận một nhóm làm việc kém chỉ vì họ xuất hiện trong nhiều thay đổi. Có thể nhóm đó sở hữu một capability dùng chung mà các ranh giới consumer đang phụ thuộc quá sâu.

## 15. Các metric bổ trợ để tránh kết luận sai

Ba số lượng chính không mô tả đầy đủ chi phí thay đổi. Có thể theo dõi thêm:

- **Lead time for change:** thời gian từ khi thay đổi được chấp nhận đến khi kết quả có trong production.
- **Coordination wait time:** thời gian chờ hành động hoặc quyết định từ nhóm khác.
- **Change failure rate:** tỷ lệ thay đổi gây incident, rollback hoặc hotfix theo định nghĩa của tổ chức.
- **Rollback coupling:** số đơn vị khác phải rollback hoặc thay đổi khi một đơn vị được rollback.
- **Consumer compatibility:** số consumer có thể chạy với cả phiên bản hợp đồng cũ và mới.
- **Independent deployability:** tỷ lệ thay đổi có thể deploy từng component mà không cần release đồng bộ.

Các metric này giúp kiểm tra xem giảm số nhóm có làm tăng rủi ro hoặc làm thời gian phát hành tệ hơn không. Ví dụ, tách một module thành nhiều service có thể làm số release units tăng nhưng giảm số nhóm phải cùng quyết định. Điều đó có thể là cải thiện hoặc có thể chỉ chuyển chi phí sang vận hành; cần nhìn cả lead time, reliability và ownership.

## 16. Thiết kế bảng theo dõi và nhịp review

Một dashboard tối giản có thể hiển thị:

| Chỉ số | Kỳ hiện tại | Kỳ trước | Xu hướng cần xem |
| --- | ---: | ---: | --- |
| Median team count | 2 | 3 | Có ít nhóm cần tham gia hơn không? |
| P75 coordination steps | 4 | 6 | Các thay đổi phức tạp có ít bước hơn không? |
| Median release units | 2 | 2 | Có giữ được deploy độc lập không? |
| Synchronized release rate | 18% | 32% | Có ít thay đổi phải đồng bộ lịch hơn không? |
| Median coordination wait | 7 giờ | 12 giờ | Thời gian chờ có giảm không? |
| Change failure rate | 4% | 3% | Có đánh đổi độ tin cậy không? |

Số liệu trong bảng chỉ là ví dụ. Không nên đặt ngưỡng chung cho mọi tổ chức. Mỗi nhóm cần lấy baseline của chính mình, xác định loại thay đổi được tính và chọn chu kỳ review phù hợp.

Một nhịp review có thể là:

1. Thu thập các change item đã hoàn tất trong kỳ.
2. Kiểm tra dữ liệu thiếu hoặc cách đếm không nhất quán.
3. Xem median, P75 và tỷ lệ cross-team/synchronized release.
4. Chọn một vài thay đổi có chi phí phối hợp cao để truy nguyên.
5. Chọn một cải tiến ranh giới có thể thử nghiệm.
6. Theo dõi cùng loại thay đổi trong các kỳ tiếp theo.

Không cần họp chỉ để đọc dashboard. Review nên tập trung vào quyết định thiết kế, ownership hoặc tự động hóa có thể làm giảm thời gian chờ và rủi ro.

## 17. Quy trình đo cho một thay đổi cụ thể

Khi bắt đầu đo một change item, hãy làm theo trình tự:

1. **Mô tả kết quả.** Viết một câu nêu điều gì phải thay đổi đối với người dùng hoặc hệ thống.
2. **Xác định phạm vi.** Liệt kê component, service, schema, library và config liên quan.
3. **Gắn owner.** Ghi các nhóm thực sự phải sửa, quyết định, kiểm thử hoặc triển khai.
4. **Ghi bước phối hợp.** Mỗi bước cần nhóm yêu cầu, nhóm phản hồi, hành động và kết quả cụ thể.
5. **Ghi release units.** Liệt kê artifact/service phải deploy để kết quả hoạt động.
6. **Ghi release windows.** Xác định có cần triển khai cùng đợt hoặc theo thứ tự bắt buộc không.
7. **Đo thời gian chờ.** Phân biệt thời gian chờ cộng dồn và thời gian trên đường găng.
8. **Ghi rủi ro và ngoại lệ.** Nêu lý do cần phối hợp nếu đó là yêu cầu bảo mật, pháp lý hoặc dữ liệu.
9. **Kiểm tra kết quả.** Xác nhận metric phản ánh cùng một change outcome và cách đếm đã thống nhất.
10. **Rút ra một câu hỏi thiết kế.** Xác định hợp đồng, ownership hoặc bước thủ công nào có thể được cải thiện.

Checklist:

- Change item có một kết quả đủ rõ và không gom nhiều thay đổi độc lập không?
- Team count có chỉ tính nhóm cần hành động hoặc quyết định không?
- Bước phối hợp có được đếm theo kết quả, không theo số tin nhắn không?
- Handoff có được phân biệt với bước phối hợp không?
- Release count có dùng cùng quy ước về release unit không?
- Deployment event, release window và feature activation có được ghi riêng không?
- Thời gian chờ cộng dồn có được phân biệt với thời gian đường găng không?
- Thay đổi có được phân loại theo kích thước, rủi ro và loại công việc không?
- Metric có được dùng để tìm điểm nghẽn thay vì xếp hạng nhóm không?
- Có metric chất lượng để phát hiện đánh đổi về độ tin cậy không?

## 18. Kết luận

Đếm số nhóm, bước phối hợp và bản phát hành cho một thay đổi giúp nhìn thấy chi phí liên kết ở cấp quy trình. Team count cho biết có bao nhiêu nhóm thực sự phải hành động; coordination steps cho biết cần bao nhiêu quyết định hoặc hoạt động liên nhóm; release count cho biết bao nhiêu đơn vị production cần triển khai. Ghi thêm release windows và thời gian chờ giúp phân biệt deploy độc lập với yêu cầu đồng bộ.

Hãy định nghĩa change item và quy tắc đếm rõ ràng, so sánh các thay đổi cùng loại, theo dõi median và phân vị, rồi dùng các trường hợp có chi phí cao để xem lại ownership, contract, adapter và khả năng tương thích ngược. Mục tiêu là giảm phối hợp không cần thiết trong khi vẫn giữ chất lượng, an toàn và trách nhiệm cộng tác. Metric tốt giúp nhóm nhìn thấy nơi kiến trúc đang buộc họ chờ nhau và chọn đúng ranh giới để cải thiện.
