# Lập bản đồ trách nhiệm của tư vấn cấu hình, nhóm phát triển và đội vận hành cho một thay đổi liên phân hệ

## 1. Mục tiêu của bản đồ trách nhiệm

Một thay đổi SAP liên phân hệ thường gồm nhiều phần: quy tắc nghiệp vụ, cấu hình, dữ liệu chủ, chương trình, giao diện, quyền truy cập, cách triển khai và cách hỗ trợ sau triển khai. Nếu chỉ ghi “functional làm cấu hình, developer làm chương trình, vận hành đưa lên hệ thống”, dự án vẫn chưa biết ai xử lý tình huống một thông điệp đã vào SAP nhưng phản hồi bị mất, ai xác nhận bút toán đúng, hoặc ai quyết định có được chạy lại giao dịch.

**Bản đồ trách nhiệm** nối từng kết quả cần đạt với người thực hiện, người có quyền xác nhận, nhóm cần phối hợp và bằng chứng bàn giao. Bản đồ phải đi theo một thay đổi cụ thể từ yêu cầu đến vận hành; một sơ đồ tổ chức chung chưa đủ để điều phối công việc này.

Trong **SAP_FUNCTIONAL**, một thay đổi cần được xem xét qua tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics khi các phạm vi đó bị ảnh hưởng. Không bắt buộc mọi thay đổi chạm tất cả phân hệ. Điều quan trọng là xác định đúng tác động, đối chiếu dữ liệu chủ, chứng từ và bút toán ở những phân hệ thực sự liên quan.

Sau bài này, người học có thể lập bản đồ trách nhiệm cho một thay đổi, thiết kế điểm bàn giao giữa cấu hình, phát triển và vận hành, đồng thời chỉ ra ai quyết định và ai kiểm chứng ở các tình huống lỗi xuyên hệ thống.

## 2. Chọn một thay đổi đủ cụ thể để lập bản đồ

### 2.1. Tình huống học tập CHG-WMS-017

Doanh nghiệp dùng một hệ thống quản lý kho bên ngoài, gọi là WMS. Trước thay đổi, kho xuất nguyên vật liệu cho sản xuất rồi người dùng nhập nghiệp vụ tương ứng vào SAP. Doanh nghiệp muốn tự động gửi sự kiện xuất vật tư từ WMS sang SAP để giảm nhập lại.

Phạm vi thay đổi giả định:

- WMS gửi sự kiện xuất vật tư cho một lệnh sản xuất đã tồn tại.
- SAP kiểm tra dữ liệu và ghi nhận nghiệp vụ theo giải pháp được thiết kế.
- Cần liên kết sự kiện WMS với chứng từ SAP để truy vết và tránh ghi nhận trùng.
- Có luồng đảo một phần, tham chiếu sự kiện xuất gốc.
- Người dùng và nhóm hỗ trợ xem được trạng thái thành công, lỗi nghiệp vụ hoặc cần đối chiếu.
- Không bao gồm tạo lệnh sản xuất, nhập thành phẩm hoặc hóa đơn nhà cung cấp.

Ví dụ này liên quan logistics, quản lý vật tư, sản xuất, kế toán và kiểm soát chi phí. WMS ở đây là hệ thống giả định, không mặc định là một sản phẩm SAP cụ thể. API, công cụ tích hợp, loại nghiệp vụ và cơ chế chuyển thay đổi phải được xác nhận theo phiên bản và kiến trúc thực tế.

### 2.2. Dữ kiện dùng để kiểm chứng

Giả định vật tư M có tồn đầu là 1.000 kg và giá trị dùng trong ví dụ là 80.000 VND/kg. Sự kiện xuất WMS-1001 có số lượng 12 kg, gắn với lệnh sản xuất P-01. Sau đó sự kiện WMS-1002 đảo 2 kg của lần xuất này.

Để tập trung vào trách nhiệm, giả định giá trị đơn vị không thay đổi, không có giao dịch khác, không có chênh lệch định giá hoặc tiền tệ. Các số liệu dưới đây chỉ là ảnh hưởng của các sự kiện trong bài, không phải tổng chi phí của cả lệnh.

| Sự kiện | Tác động số lượng tồn | Giá trị tương ứng | Tác động chi phí được theo dõi cho lệnh trong ví dụ |
|---|---:|---:|---:|
| Xuất 12 kg | Giảm 12 kg | 960.000 VND | Tăng 960.000 VND |
| Đảo 2 kg của lần xuất | Tăng 2 kg | 160.000 VND | Giảm 160.000 VND |
| Ảnh hưởng ròng | Giảm 10 kg | 800.000 VND | Tăng 800.000 VND |

Theo các giả định, tồn cuối phải là 990 kg. Nếu không có điều kiện làm thay đổi cách ghi nhận, bút toán khái quát của lần xuất là Nợ tài khoản chi phí tiêu hao có đối tượng lệnh liên quan, Có tài khoản tồn kho; lần đảo phản ánh chiều ngược lại cho phần đảo. Tài khoản và cách đối chiếu thực tế phải theo thiết kế kế toán của hệ thống.

Mục tiêu không chỉ là thông điệp có trạng thái xanh. Phải chứng minh một sự kiện hợp lệ tạo đúng nghiệp vụ, đúng số lượng, đúng giá trị và đúng đối tượng chi phí; sự kiện trùng không tạo thêm tác động.

## 3. Phân rã thay đổi thành kết quả cần bàn giao

Trước khi gán người, chia thay đổi thành những phần có thể kiểm chứng độc lập.

| Nhóm kết quả | Nội dung của CHG-WMS-017 | Bằng chứng cần có |
|---|---|---|
| Quy tắc nghiệp vụ | Điều kiện được xuất, thời điểm ghi nhận, quy tắc đảo và xử lý ngoại lệ | Yêu cầu và quyết định của người có thẩm quyền |
| Thiết kế chức năng | Ánh xạ sự kiện WMS sang nghiệp vụ SAP, kiểm tra dữ liệu và tác động phân hệ | Đặc tả chức năng, sơ đồ trạng thái và tiêu chí chấp nhận |
| Cấu hình | Các thiết lập hỗ trợ nghiệp vụ đã chọn trong phạm vi hệ thống | Hồ sơ cấu hình và kiểm tra phụ thuộc |
| Dữ liệu chủ | Vật tư, đơn vị tính, phạm vi kho, lệnh và thuộc tính liên quan | Bộ dữ liệu đã xác minh và chủ sở hữu dữ liệu |
| Chương trình, tích hợp | Nhận thông điệp, ánh xạ, gọi chức năng được hỗ trợ, trả kết quả, kiểm soát trùng | Thiết kế kỹ thuật, bản xây dựng và kết quả kiểm thử kỹ thuật |
| Phân quyền, kết nối | Quyền của người dùng và tài khoản kỹ thuật, cấu hình kết nối | Phê duyệt phù hợp và kết quả kiểm tra |
| Kiểm thử xuyên quy trình | Đối chiếu WMS, SAP, tồn kho, chứng từ và chi phí | Kịch bản, chứng từ và kết quả đã xác nhận |
| Triển khai | Trình tự chuyển cấu hình, chương trình, thiết lập tích hợp và dữ liệu phụ thuộc | Kế hoạch triển khai và kết quả thực hiện |
| Vận hành | Giám sát, phân loại lỗi, đối chiếu, xử lý lại và chuyển cấp | Runbook, danh sách đầu mối và diễn tập xử lý |

Nếu một phần không cần thay đổi, vẫn nên ghi “đã kiểm tra, không phát sinh thay đổi” cùng căn cứ. Ví dụ, không tạo vai trò mới nhưng cần xác nhận tài khoản tích hợp hiện có chỉ có quyền phù hợp với nhiệm vụ.

## 4. Ranh giới của ba nhóm chính

### 4.1. Tư vấn cấu hình và các functional liên quan

Functional chịu trách nhiệm làm rõ hành vi nghiệp vụ, giải thích tác động giữa các phân hệ, chuẩn bị thiết kế chức năng và cấu hình phần được phân công. Với ví dụ này, cần phối hợp chuyên môn vật tư, sản xuất, kế toán và kiểm soát chi phí.

Những nội dung functional phải trả lời hoặc phối hợp xác nhận gồm:

- Dữ liệu nào bắt buộc trước khi xuất vật tư?
- Đơn vị tính và phạm vi tổ chức được hiểu thế nào?
- Ngày nghiệp vụ, ngày ghi nhận và kỳ liên quan phải được kiểm tra ra sao?
- Lệnh nào được phép nhận chi phí, với những trạng thái và điều kiện nào?
- Đảo toàn phần và một phần cần tham chiếu gì, giới hạn bao nhiêu?
- Kết quả nào chứng minh số lượng, giá trị và đối tượng chi phí đúng?
- Lỗi nào phải trả về người dùng để sửa nguồn, lỗi nào được xử lý lại?

Functional không chỉ gửi tên trường rồi chờ chương trình. Cần nêu ý nghĩa, quy tắc và kết quả mong đợi để nhóm phát triển và vận hành có thể thực hiện nhất quán.

### 4.2. Nhóm phát triển và tích hợp

Nhóm phát triển chuyển thiết kế thành hành vi kỹ thuật: tiếp nhận, kiểm tra định dạng, ánh xạ, thực hiện lời gọi hoặc xử lý được hỗ trợ, lưu liên kết và trả trạng thái. Nhóm này phải đánh giá tính khả thi và làm rõ những giới hạn như giao dịch không đồng bộ, thời gian chờ, khả năng đối chiếu và xử lý lại.

Các đầu việc quan trọng gồm kiểm soát khóa sự kiện, cơ chế chống ghi trùng, xử lý đồng thời, ghi log đủ truy vết và xử lý trường hợp đã tạo chứng từ nhưng chưa nhận được phản hồi. Không thể mặc định một lần gửi HTTP thành công đồng nghĩa nghiệp vụ SAP đã ghi nhận thành công, hoặc một lỗi thời gian chờ đồng nghĩa chưa có chứng từ.

Nếu đặc tả chưa xác định được quy tắc, nhóm phát triển cần đặt câu hỏi và ghi vấn đề cần quyết định. Không tự chọn chính sách đảo hoặc ngày ghi nhận vì đó có thể là quyết định nghiệp vụ.

### 4.3. Đội vận hành

Đội vận hành chuẩn bị điều kiện để giải pháp được triển khai và hỗ trợ ổn định: kết nối, giám sát, lịch xử lý, cảnh báo, quyền vận hành, thông tin liên hệ và hướng dẫn xử lý theo thẩm quyền. Tùy tổ chức, công việc này có thể chia giữa vận hành SAP, vận hành tích hợp và vận hành WMS.

Vận hành cần tham gia từ thiết kế để xác nhận giải pháp có thể giám sát và phục hồi. Một giao diện chỉ phát thông báo “Error” nhưng không có mã sự kiện, trạng thái SAP hoặc cách đối chiếu sẽ khó hỗ trợ dù luồng thành công chạy tốt.

Vận hành không tự sửa quy tắc nghiệp vụ khi gặp lỗi. Quyền chạy lại, dừng luồng, chuyển xử lý thủ công hoặc yêu cầu đảo chứng từ phải được quy định rõ.

## 5. Ma trận trách nhiệm cho CHG-WMS-017

Dùng RACI với R là người thực hiện, A là người chịu trách nhiệm cuối cùng cho đầu việc, C là người cần tham vấn và I là người cần được thông báo. Trong ma trận minh họa này, mỗi đầu việc có một A. Nếu cần nhiều phê duyệt độc lập, tách thành đầu việc riêng.

| Đầu việc cụ thể | R | A | C | I |
|---|---|---|---|---|
| Xác nhận quy tắc xuất và đảo vật tư | Functional tổng hợp với key user | Chủ quy trình sản xuất được giao | Kho, kế toán, kiểm soát chi phí | Nhóm phát triển, vận hành |
| Xác nhận quy tắc ghi nhận và đối chiếu giá trị | Functional tài chính và kiểm soát chi phí | Chủ chính sách kế toán trong phạm vi | Chủ quy trình, kho, sản xuất | Phát triển, kiểm thử |
| Chốt thiết kế xuyên phân hệ | Các functional liên quan | Trưởng nhóm giải pháp | Phát triển, tích hợp, vận hành, chủ nghiệp vụ | Quản lý dự án |
| Cấu hình và lập hồ sơ | Functional phụ trách từng phần | Trưởng nhóm functional được giao | Các functional bị ảnh hưởng | Phát triển, kiểm thử, vận hành |
| Xác nhận dữ liệu chủ dùng cho thay đổi | Nhóm dữ liệu và key user | Chủ dữ liệu tương ứng | Functional | Phát triển, kiểm thử |
| Xây dựng giao diện và kiểm soát trùng | Nhóm phát triển, tích hợp | Trưởng nhóm kỹ thuật phụ trách | Functional, vận hành WMS và SAP | Quản lý kiểm thử |
| Chuẩn bị giám sát và runbook | Đội vận hành cùng nhóm phát triển cung cấp thông tin | Đầu mối vận hành dịch vụ | Functional, key user | Bộ phận hỗ trợ |
| Thực thi kiểm thử tích hợp | Functional, phát triển, vận hành theo kịch bản | Quản lý kiểm thử | Key user, chủ quy trình | Quản lý dự án |
| Nghiệm thu nghiệp vụ | Key user chạy và tổng hợp kết quả | Chủ quy trình trong thẩm quyền | Functional, kế toán, kiểm soát chi phí | Nhóm thực hiện |
| Xác nhận sẵn sàng hỗ trợ | Vận hành diễn tập và kiểm tra bàn giao | Đầu mối vận hành dịch vụ | Functional, phát triển | Quản lý thay đổi |
| Triển khai gói thay đổi đã được phê duyệt | Người triển khai theo phân công | Quản lý thay đổi hoặc vai trò được chỉ định | Functional, phát triển, vận hành các hệ thống | Người dùng bị ảnh hưởng |
| Đối chiếu nghiệp vụ sau triển khai | Key user và functional | Chủ quy trình trong thẩm quyền | Phát triển, vận hành | Quản lý thay đổi |

Đây là phân công học tập, không phải phân quyền mặc định của SAP. Dự án phải chỉ định người đảm nhiệm, giới hạn thẩm quyền và người thay thế. Trách nhiệm xác nhận sẵn sàng kỹ thuật, xác nhận vận hành và chấp nhận nghiệp vụ là những kết quả khác nhau.

Một nhóm có thể có nhiều người R, nhưng cần chỉ định đầu mối tổng hợp sản phẩm. Nếu mỗi functional chỉ xác nhận phần của mình mà không ai tổng hợp tác động xuyên phân hệ, thiết kế vẫn có thể thiếu nhất quán.

## 6. Đặc tả điểm nối giữa functional và phát triển

### 6.1. Thống nhất dữ liệu và ngữ nghĩa

Thông điệp minh họa dưới đây dùng để thảo luận hợp đồng dữ liệu; đây không phải cấu trúc API chuẩn của SAP.

```json
{
  "sourceSystem": "WMS-A",
  "eventId": "WMS-1001",
  "lineId": "001",
  "action": "ISSUE",
  "material": "M",
  "productionOrder": "P-01",
  "plant": "PLANT-A",
  "storageLocation": "STORE-A",
  "quantity": 12,
  "unit": "KG",
  "postingDate": "2026-12-15",
  "originalEventId": null
}
```

Functional và phát triển cần thống nhất thêm những điều không thể hiện đủ trong ví dụ:

| Nội dung | Quy tắc cần xác định |
|---|---|
| Khóa sự kiện | Tổ hợp nào xác định duy nhất một yêu cầu: hệ thống nguồn, eventId và lineId hay cấu trúc khác? |
| Ý nghĩa số lượng | Số lượng dương; action quyết định xuất hay đảo, tránh vừa đổi dấu vừa đổi action gây hiểu sai |
| Đơn vị tính | Mã và quy tắc chuyển đổi; nguồn xác nhận khi không khớp |
| Ngày ghi nhận | Ai cung cấp, kiểm tra nào áp dụng, có được thay đổi khi xử lý lại không? |
| Tham chiếu đảo | Sự kiện và chứng từ gốc nào; cách kiểm tra tổng lượng đã đảo |
| Cùng khóa nhưng khác nội dung | Báo xung đột và điều tra; không âm thầm coi là bản sao hợp lệ |
| Kết quả xử lý | Trạng thái nghiệp vụ, mã lỗi, tham chiếu chứng từ và thông tin đối chiếu |
| Phiên bản | Cách thay đổi hợp đồng dữ liệu mà các hệ thống vẫn hiểu đúng |

Không đưa giá trị định giá trong bài vào thông điệp rồi mặc định WMS được quyết định giá trị kế toán. Nguồn giá, quy tắc định giá và trường được phép truyền phải theo thiết kế giải pháp thực tế.

### 6.2. Chống ghi trùng là trách nhiệm chung

Functional xác định ý nghĩa nghiệp vụ của một sự kiện và kết quả đúng khi gửi lại. Nhóm phát triển thiết kế khóa, kiểm soát và tính nhất quán. Vận hành tuân thủ quy trình xử lý lại và đối chiếu. Người dùng xác nhận không phát sinh thêm tác động nghiệp vụ ngoài ý định.

SAP Cloud Integration có cơ chế Idempotent Process Call để nhận biết thông điệp đã xử lý thành công theo mã thông điệp. Tuy nhiên, chọn một thành phần kỹ thuật không tự chứng minh toàn chuỗi không bị ghi trùng, nhất là khi phản hồi và trạng thái giữa các hệ thống không đồng bộ. Cần kiểm thử trên thiết kế đầu cuối. [SAP Help — Define Idempotent Process Call](https://help.sap.com/docs/cloud-integration/sap-cloud-integration/define-idempotent-process-call).

Trong tình huống học tập, gửi lại WMS-1001 với cùng nội dung phải giữ ảnh hưởng của một lần xuất 12 kg. Nếu người vận hành đổi eventId chỉ để gửi lại sau lỗi, hệ thống có thể hiểu là giao dịch mới. Vì vậy, quy tắc khóa không được chỉ nằm trong mã nguồn; phải xuất hiện trong đặc tả và runbook.

## 7. Xác định trách nhiệm theo trạng thái và loại lỗi

Có thể thống nhất các trạng thái vận hành sau. Tên trạng thái là quy ước của dự án, không phải mã trạng thái SAP bắt buộc.

| Trạng thái hoặc tình huống | Ý nghĩa | Nhóm chủ động xử lý | Điều kiện chuyển tiếp |
|---|---|---|---|
| Đã tiếp nhận | Nhận được thông điệp, chưa chứng minh đã ghi nhận nghiệp vụ | Vận hành tích hợp theo dõi, phát triển xử lý nếu bị treo | Có kết quả kiểm tra hoặc xử lý tiếp theo |
| Lỗi định dạng | Không đọc được hoặc thiếu trường theo hợp đồng | Nhóm nguồn phối hợp phát triển tích hợp | Sửa dữ liệu nguồn hoặc quy tắc ánh xạ theo quyết định |
| Lỗi nghiệp vụ | Ví dụ vật tư, lệnh hoặc điều kiện ghi nhận không hợp lệ | Functional và key user, phối hợp chủ dữ liệu | Nguyên nhân được xử lý và đủ điều kiện thực hiện lại |
| Kết quả chưa xác định | Có thể đã tạo chứng từ nhưng mất phản hồi hoặc thiếu liên kết | Vận hành điều phối, phát triển và functional cùng đối chiếu | Xác định có hay chưa có tác động trước khi quyết định |
| Thành công có tham chiếu | Có kết quả nghiệp vụ và liên kết chứng từ để tra cứu | Vận hành theo dõi; functional và nghiệp vụ đối chiếu | Đạt tiêu chí đối chiếu của quy trình |
| Trùng đã xác nhận | Cùng khóa và cùng nội dung đã xử lý | Cơ chế kỹ thuật kiểm soát; vận hành xác minh khi cần | Trả kết quả đã có, không tạo thêm nghiệp vụ |
| Xung đột cùng khóa | Cùng khóa nhưng nội dung khác | Nhóm nguồn, functional và phát triển | Có quyết định sửa nguồn hoặc tạo yêu cầu mới đúng quy tắc |

Lỗi nghiệp vụ không đồng nghĩa lỗi cấu hình. Một lệnh không hợp lệ có thể do chọn sai dữ liệu giao dịch; thiếu quyền có thể do thiết lập tài khoản; một thông báo lỗi kỹ thuật có thể che giấu việc chứng từ đã được tạo. Bản đồ trách nhiệm phải cho phép điều tra theo bằng chứng thay vì chuyển việc chỉ theo chữ trên thông báo.

### Quy tắc xử lý lại cần làm rõ

Trước khi vận hành chạy lại, cần biết:

1. Có thể chứng minh giao dịch chưa ghi nhận hay không?
2. Nếu đã ghi nhận, đã có liên kết để trả lại kết quả cũ chưa?
3. Nếu chưa rõ, ai thực hiện đối chiếu và ai quyết định cách xử lý?
4. Nội dung thông điệp có thay đổi không, và ai phê duyệt thay đổi nghiệp vụ đó?
5. Có giới hạn số lần, khoảng thời gian và điều kiện chạy lại không?
6. Ai xác nhận số lượng, giá trị và trạng thái sau xử lý?

Vận hành thực hiện thao tác đã được cho phép; functional xác nhận quy tắc và kết quả nghiệp vụ; phát triển giải thích trạng thái kỹ thuật và hỗ trợ khi cơ chế không hoạt động đúng.

## 8. Các điểm bàn giao cần có tiêu chí nhận

| Bàn giao | Bên giao | Bên nhận | Tiêu chí nhận |
|---|---|---|---|
| Thiết kế chức năng sang phát triển | Functional | Phát triển, tích hợp | Đủ quy tắc, dữ liệu, luồng lỗi, ca mẫu và quyết định còn mở đã được chỉ rõ |
| Bản xây dựng sang kiểm thử | Phát triển, functional cấu hình | Nhóm kiểm thử và các bên thực thi | Đúng phiên bản, phụ thuộc sẵn có, kiểm tra ban đầu đạt và có cách truy vết |
| Giải pháp sang vận hành | Functional và phát triển | Đội vận hành | Có giám sát, runbook, quyền cần thiết, đầu mối và diễn tập tình huống lỗi |
| Kết quả kiểm thử sang nghiệm thu | Nhóm kiểm thử và key user | Chủ quy trình | Có bằng chứng, phạm vi bao phủ và lỗi hoặc giới hạn còn mở |
| Kết quả triển khai sang nghiệp vụ | Đội triển khai | Functional và key user | Các thành phần đã đúng phiên bản, kết nối sẵn sàng và có thể chạy kiểm tra nghiệp vụ |

Một tài liệu đã gửi chưa đồng nghĩa bàn giao hoàn tất. Bên nhận cần xác nhận đủ điều kiện dùng sản phẩm bàn giao. Nếu thiếu điều kiện, ghi rõ phần thiếu, người bổ sung và thời hạn.

## 9. Phối hợp chuyển thay đổi qua các môi trường

Không phải toàn bộ thay đổi nằm trong một gói. CHG-WMS-017 có thể gồm cấu hình SAP, chương trình, luồng tích hợp, thiết lập kết nối, quyền, bảng ánh xạ và cấu hình WMS. Một phần có thể chuyển tự động; một phần cần thiết lập theo môi trường. Dự án phải xác định chính xác cơ chế cho từng thành phần.

SAP mô tả riêng việc chuyển cấu hình và các đối tượng phát triển qua môi trường trong mô hình Public Edition. Điều này nhắc rằng nhóm phải nhận diện loại đối tượng, phụ thuộc và người thực hiện; không mặc định một thao tác chuyển gói sẽ bao phủ mọi thứ trong mọi mô hình SAP. [SAP Learning — Processing Transports](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/processing-transports-in-sap-s-4hana-cloud-public-edition_cb8abf97-aab1-4c3f-b5dc-b12bd8b2ad67).

Một kế hoạch triển khai nên có:

| Thành phần | Người cung cấp | Người thực hiện ở môi trường đích | Kiểm tra sau thực hiện |
|---|---|---|---|
| Cấu hình nghiệp vụ | Functional | Vai trò triển khai được giao | Functional xác nhận giá trị và phụ thuộc |
| Chương trình hoặc phần mở rộng | Phát triển | Vai trò triển khai được giao | Kiểm tra phiên bản và chức năng |
| Luồng và ánh xạ tích hợp | Nhóm tích hợp | Vận hành hoặc người triển khai tích hợp | Kiểm tra kết nối, định tuyến và trạng thái |
| Quyền và tài khoản kỹ thuật | Nhóm phân quyền, quản lý định danh | Người được giao theo quy trình | Kiểm tra quyền cần thiết và giới hạn |
| Dữ liệu hoặc ánh xạ theo môi trường | Chủ dữ liệu và nhóm nguồn | Người quản lý dữ liệu tương ứng | Đối chiếu phạm vi, mã và hiệu lực |
| Giám sát và runbook | Vận hành cùng nhóm xây dựng | Đội vận hành | Cảnh báo đến đúng đầu mối; chạy thử tra cứu và xử lý |

Trước khi bật luồng, cần thống nhất điểm chuyển từ nhập tay sang tự động và cách xử lý giao dịch đang chờ. Nếu cả hai cách cùng ghi nhận một lần xuất kho, cơ chế chống trùng theo eventId của giao diện có thể không nhận ra giao dịch nhập tay.

## 10. Phục hồi thay đổi khác với đảo giao dịch nghiệp vụ

Khôi phục chương trình hoặc cấu hình về phiên bản trước không tự đảo những chứng từ đã ghi nhận. Đây là điểm phải phân công rõ trước triển khai.

Nếu có vấn đề sau khi bật giao diện, kế hoạch xử lý cần tách:

- **Kiểm soát luồng mới:** ai được dừng tiếp nhận hoặc tạm dừng xử lý, và bằng cách nào giữ được danh sách sự kiện đang chờ.
- **Đối chiếu tác động đã phát sinh:** sự kiện nào đã thành công, thất bại hoặc chưa xác định; chứng từ và giá trị liên quan là gì.
- **Phục hồi thành phần kỹ thuật:** phiên bản nào cần khôi phục, có phụ thuộc nào và ai thực hiện.
- **Sửa sai nghiệp vụ:** có cần đảo hoặc điều chỉnh chứng từ không, ai có quyền quyết định và ai thực hiện.
- **Tiếp tục vận hành:** khi nào được mở lại luồng, xử lý hàng chờ ra sao và ai xác nhận đối chiếu cuối.

Trong ví dụ, nếu WMS-1001 đã tạo lần xuất 12 kg, việc tắt giao diện không đưa tồn kho từ 988 kg về 1.000 kg. Muốn thay đổi tác động nghiệp vụ phải có giao dịch phù hợp và căn cứ nghiệp vụ tương ứng. Không sửa trực tiếp số liệu để làm báo cáo trông khớp.

## 11. Kiểm thử để chứng minh bản đồ trách nhiệm có thể vận hành

Ngoài luồng thành công, cần diễn tập tình huống buộc các nhóm phối hợp.

| Ca | Tình huống | Kết quả cần chứng minh | Nhóm phối hợp chính |
|---|---|---|---|
| TC-01 | Xuất hợp lệ 12 kg | Một tác động xuất đúng; liên kết sự kiện và chứng từ; số lượng, giá trị và lệnh đúng | Functional, phát triển, key user |
| TC-02 | Gửi lại cùng khóa, cùng nội dung | Không phát sinh lần xuất thứ hai; trả hoặc tra được kết quả đã có | Phát triển, vận hành, functional |
| TC-03 | Cùng khóa nhưng đổi số lượng | Xung đột được nhận diện, không âm thầm sửa tác động đã có | Nhóm nguồn, phát triển, functional |
| TC-04 | Mất phản hồi sau khi SAP có thể đã xử lý | Không chạy lại mù; xác định được trạng thái và xử lý theo quy trình | Vận hành, phát triển, functional |
| TC-05 | Vật tư hoặc đơn vị tính không hợp lệ | Không ghi nhận sai nghiệp vụ; lỗi có đủ thông tin để giao đúng người | Nhóm dữ liệu, functional, nhóm nguồn |
| TC-06 | Đảo 2 kg tham chiếu đúng lần xuất | Tồn tăng 2 kg, ảnh hưởng chi phí giảm 160.000 VND theo giả định | Functional vật tư, sản xuất, tài chính và key user |
| TC-07 | Đảo vượt phần còn được đảo | Xử lý theo quy tắc đã duyệt; không tạo tác động vượt điều kiện cho phép | Functional, phát triển, key user |
| TC-08 | Tài khoản tích hợp thiếu quyền | Nhận diện đúng nguyên nhân, không bỏ qua kiểm soát để chạy tiếp | Phân quyền, vận hành, phát triển |
| TC-09 | Chưa đủ phụ thuộc sau chuyển thay đổi | Nhận biết phần thiếu, dừng đúng bước và giao đúng đầu mối | Triển khai, functional, phát triển, vận hành |
| TC-10 | Dừng luồng rồi mở lại | Hàng chờ được đối chiếu; không mất sự kiện và không ghi trùng | Vận hành các hệ thống, phát triển, key user |

Một lần chạy thử phải ghi người thực hiện, thời điểm, dữ liệu, bằng chứng, kết quả và việc còn mở. Với ca mất phản hồi, cần mô phỏng đúng thời điểm lỗi; chỉ ngắt kết nối trước khi gửi chưa chứng minh cách xử lý trường hợp SAP đã tạo chứng từ.

Chủ quy trình nghiệm thu kết quả nghiệp vụ trong thẩm quyền. Đầu mối vận hành xác nhận khả năng theo dõi và xử lý. Nhóm kỹ thuật xác nhận các tiêu chí kỹ thuật. Những xác nhận này bổ sung cho nhau.

## 12. Nội dung runbook mà ba nhóm cần cùng hoàn thiện

Runbook là hướng dẫn vận hành giải pháp. Với CHG-WMS-017, nội dung tối thiểu gồm:

1. Sơ đồ luồng và phạm vi hỗ trợ.
2. Cách tìm sự kiện bằng khóa nguồn, chứng từ SAP và thời điểm.
3. Ý nghĩa trạng thái, mã lỗi và điểm tra cứu liên quan.
4. Cách phân biệt chưa xử lý, đã xử lý, xử lý trùng và chưa xác định.
5. Điều kiện được xử lý lại, người được thao tác và bằng chứng cần giữ.
6. Cách đối chiếu số lượng, giá trị và đối tượng chi phí.
7. Cách dừng, mở lại luồng và quản lý hàng chờ theo thẩm quyền.
8. Đầu mối functional, phát triển, vận hành WMS, vận hành SAP và người thay thế.
9. Cách chuyển cấp khi vượt thời gian hoặc mức ảnh hưởng được quy định.
10. Hướng dẫn đóng sự cố và xác nhận nghiệp vụ sau khắc phục.

Functional cung cấp ý nghĩa và cách đối chiếu nghiệp vụ; phát triển cung cấp trạng thái kỹ thuật và cơ chế tra cứu; vận hành kiểm tra hướng dẫn có thể thực hiện với quyền và công cụ được cấp. Nên diễn tập bằng một sự cố mẫu thay vì chỉ yêu cầu các nhóm đọc tài liệu.

## 13. Bài tập lập bản đồ trách nhiệm

### Đề bài

CHG-WMS-017 đã được triển khai thử. Có chuỗi sự kiện sau, độc lập với các ca kiểm thử khác:

1. WMS-1001 xuất 12 kg vật tư M cho lệnh P-01. SAP đã ghi nhận nhưng WMS không nhận được phản hồi.
2. WMS gửi lại đúng khóa và nội dung của WMS-1001.
3. WMS-1002 đảo 2 kg, tham chiếu WMS-1001, đáp ứng điều kiện nghiệp vụ.
4. WMS-1003 gửi một vật tư không tồn tại trong phạm vi sử dụng; nghiệp vụ này bị từ chối trước khi ghi nhận.

Giữ các giả định tồn đầu 1.000 kg, giá trị 80.000 VND/kg và không có giao dịch khác. Thiết kế yêu cầu sự kiện trùng không tạo thêm nghiệp vụ. Chưa có bằng chứng rằng việc gửi lại ở bước 2 đã thực hiện đúng thiết kế.

Hãy trả lời:

- Ai điều phối khi kết quả của WMS-1001 chưa rõ, ai kiểm tra trạng thái kỹ thuật và ai xác minh tác động nghiệp vụ?
- Trước khi chạy lại, cần những bằng chứng nào?
- Nếu giải pháp hoạt động đúng, tồn cuối và ảnh hưởng chi phí ròng là bao nhiêu?
- Ai chịu trách nhiệm sửa WMS-1003 và điều kiện nào cho phép xử lý lại?
- Cần phân công những đầu việc nào trước khi chấp nhận giải pháp cho vận hành?
- Nếu phát hiện bước 2 đã ghi trùng, có thể chỉ khôi phục chương trình là đủ không?

### Gợi ý tự đối chiếu

**Điều phối và điều tra:** Đầu mối vận hành tiếp nhận và điều phối sự cố theo phân công. Phát triển hoặc tích hợp kiểm tra log, khóa và kết quả xử lý; functional cùng key user kiểm tra chứng từ, tồn kho và đối tượng chi phí. Chủ nghiệp vụ quyết định cách xử lý khi cần sửa tác động nghiệp vụ hoặc chấp nhận ngoại lệ.

**Bằng chứng trước xử lý lại:** Cần khóa sự kiện, nội dung, lịch sử gửi, trạng thái các hệ thống, liên kết chứng từ nếu có và kết quả tra cứu giao dịch thực tế. Phải xác định có hay chưa có tác động; nếu chưa xác định được, dùng quy trình đối chiếu chứ không tạo eventId mới để thử lại.

**Số liệu mong đợi:** Khi WMS-1001 chỉ có một tác động, WMS-1002 đảo hợp lệ 2 kg và WMS-1003 không ghi nhận, lượng giảm ròng là 12 − 2 = 10 kg. Tồn cuối là 1.000 − 10 = 990 kg. Ảnh hưởng chi phí ròng là 960.000 − 160.000 = 800.000 VND. Đây là kết quả mong đợi; cần đối chiếu bằng chứng để biết kết quả thực tế của bước 2.

**Sự kiện lỗi dữ liệu:** Nhóm nguồn phối hợp chủ dữ liệu và functional xác định mã vật tư sai hay dữ liệu chủ chưa đủ điều kiện. Chủ dữ liệu xác nhận phần dữ liệu thuộc phạm vi của mình. Sau khi nguyên nhân được sửa, cần kiểm tra điều kiện nghiệp vụ và quy tắc giữ hoặc thay khóa trước xử lý lại. Không sửa mã tùy ý chỉ để thông điệp qua được.

**Trước chấp nhận vận hành:** Cần hoàn tất kiểm thử chống trùng và mất phản hồi; xác nhận đối chiếu xuyên phân hệ; phân công quyền dừng hoặc chạy lại; có cảnh báo, runbook và người thay thế; xác nhận gói triển khai và phụ thuộc. Chủ quy trình, đầu mối kỹ thuật và vận hành xác nhận các phần thuộc trách nhiệm của mình.

**Nếu đã ghi trùng:** Khôi phục chương trình chỉ xử lý hành vi về sau, không tự xóa tác động đã ghi. Cần kiểm soát luồng mới, xác định chứng từ trùng, có quyết định sửa nghiệp vụ, thực hiện theo quyền và kiểm tra lại tồn, giá trị, chi phí cùng liên kết sự kiện.

## 14. Tiêu chí hoàn thành bản đồ trách nhiệm

Bản đồ đủ để sử dụng khi mỗi thành phần thay đổi có người thực hiện, người xác nhận, sản phẩm và phụ thuộc; mỗi điểm bàn giao có tiêu chí nhận; mỗi trạng thái lỗi có đầu mối điều phối; mỗi thao tác xử lý lại hoặc sửa sai có điều kiện và thẩm quyền rõ ràng.

Quan trọng hơn, các nhóm đã dùng bản đồ đó để thực hiện một tình huống thành công và một tình huống lỗi xuyên hệ thống. Khi có thể truy từ sự kiện nguồn đến chứng từ, bút toán, người quyết định và kết quả đối chiếu, trách nhiệm đã trở thành cách làm việc có thể kiểm chứng.
