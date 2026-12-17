# Thiết lập validation hoặc substitution khi công cụ và phạm vi cho phép

Trong nghiệp vụ SAP, không phải dữ liệu nào nhập đủ cũng đúng, và không phải giá trị để trống nào cũng nên được điền tự động. Một dòng chi phí có thể đã có cost center nhưng thuộc nhóm không được phép; một dòng khác có thể cần một giá trị mặc định đã được thiết kế. Validation và substitution giải quyết hai nhu cầu đó bằng những cách khác nhau.

**Validation** kiểm tra dữ liệu theo điều kiện và đưa ra phản ứng khi không đáp ứng. **Substitution** điền, suy dẫn, thay hoặc xóa giá trị theo quy tắc được công cụ cho phép. Cả hai đều cần phạm vi rõ, đúng thời điểm thực thi và bằng chứng rằng chúng tác động đúng chứng từ.

Bài học hướng dẫn SAP Functional lựa chọn, thiết lập và kiểm chứng rule trong phạm vi công cụ hỗ trợ. Nội dung phân biệt giải pháp cổ điển trên ECC/S/4HANA on-premise hoặc Private Edition với app rule theo business context/event trên các môi trường S/4HANA tương ứng, gồm Public Edition. Không áp dụng một công cụ, danh sách field hoặc thứ tự chạy cho mọi edition và release.

## 1. Chọn đúng cơ chế cho đúng vấn đề

Trước khi tạo rule, mô tả vấn đề bằng một giao dịch cụ thể: dữ liệu đến từ đâu, điều kiện nào xác định phạm vi, giá trị nào được chấp nhận và hệ thống phải phản ứng ra sao.

| Nhu cầu | Cơ chế cần xem trước | Điều cần tránh |
|---|---|---|
| Mọi dòng của một nhóm account đều phải có một field | Field status nếu đúng phạm vi | Tạo validation trùng với kiểm soát chuẩn mà không có lý do |
| Một tổ hợp field chỉ được dùng trong điều kiện cụ thể | Validation | Chỉ kiểm tra field có giá trị nhưng bỏ qua tính đúng |
| Có một giá trị mặc định hợp lệ, không được ghi đè giá trị đã có | Cơ chế default/derivation chuẩn hoặc substitution được hỗ trợ | Điền bừa vào mọi dòng lỗi |
| Giá trị nguồn cần biến đổi theo quy tắc được chấp nhận | Substitution, nếu target field và event cho phép | Sửa âm thầm dữ liệu nguồn hợp lệ |
| Thiếu master data, dữ liệu hết hiệu lực | Sửa quy trình dữ liệu | Dùng rule để bỏ qua kiểm tra |
| Account determination chọn sai tài khoản | Kiểm tra quy tắc xác định tài khoản | Dùng substitution đổi account bị bảo vệ |
| Nguồn tích hợp không truyền dữ liệu cần thiết | Thiết kế mapping và cơ chế nguồn/đích | Coi default chung là cách sửa mọi lỗi tích hợp |

Một rule không thay thế thiết kế account, field status, kỳ kế toán, quyền hoặc dữ liệu chủ. Nếu vấn đề thuộc cấu hình chuẩn đã có cơ chế phù hợp, xử lý ở đúng lớp thường rõ ràng hơn việc bổ sung rule.

Ví dụ, “mọi chi phí phải có cost center C1001” quá rộng nếu có luồng hợp lệ dùng internal order hoặc WBS. Cần xác định account và giao dịch nào thực sự chỉ được ghi vào cost center, phần nào được phép dùng đối tượng khác.

SAP giới thiệu sự khác nhau giữa validation, substitution và các bước chọn application area/callup point tại [Understanding the Basics of Validation and Substitution](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-the-basics-of-validation-and-substitution).

## 2. Hiểu logic của validation và substitution

### 2.1. Validation gồm phạm vi, điều kiện đúng và thông báo

Một rule kiểm tra cần phân biệt:

- **Precondition/prerequisite:** khi nào rule cần được đánh giá.
- **Check/validation:** điều gì phải đúng trong phạm vi đó.
- **Message/control level:** làm gì khi check không đúng.

Ví dụ bằng ngôn ngữ nghiệp vụ:

    Phạm vi:
      Company code V100 và G/L account 642100

    Điều phải đúng:
      Cost center là C1001 hoặc C1002

    Khi không đúng:
      Báo lỗi giải thích và không cho hoàn tất posting

Các tên trên chỉ là cấu trúc mô tả, không phải cú pháp có thể dán vào SAP.

Bảng logic:

| Precondition | Check | Phản ứng của riêng rule |
|---|---|---|
| Sai | Không cần đánh giá trong phạm vi này | Không chặn bởi rule |
| Đúng | Đúng | Qua kiểm tra |
| Đúng | Sai | Phát thông báo theo mức kiểm soát |
| Chưa xác định được dữ liệu cần đọc | Không được suy thành đạt | Cần kiểm tra context, thời điểm và cách xử lý |

Precondition sai không có nghĩa dữ liệu đã đúng mọi nghiệp vụ. Nó chỉ nằm ngoài rule đang xét. Một rule bị viết sai phạm vi có thể để lọt chứng từ mà không có lỗi kỹ thuật nào.

SAP giải thích validation theo prerequisite/check/message và phản ứng khi điều kiện không đáp ứng tại [SAP Help: What Are Validations?](https://help.sap.com/docs/SAP_ERP_SPV/49fc4b036bc14cceb9bcf1a45e472f20/25bed953189a424de10000000a174cb4.html).

### 2.2. Substitution cần target và chính sách ghi đè

Substitution phải nêu rõ:

1. Khi nào được chạy?
2. Field đích nào được phép thay đổi tại thời điểm đó?
3. Giá trị đến từ constant, field/function hay lookup nào?
4. Chỉ điền khi trống hay được ghi đè?
5. Nếu không tìm thấy giá trị nguồn thì phản ứng thế nào?
6. Giá trị sau thay đổi cần được kiểm tra ra sao?

Ví dụ: “V100/642100, nếu Item Text còn trống thì điền ‘Chi phí văn phòng’; nếu đã có text thì giữ nguyên”. Đây là default có phạm vi. Nó khác với “luôn thay text của mọi chi phí”, vì cách thứ hai có thể làm mất diễn giải hợp lệ từ người dùng hoặc chứng từ nguồn.

Không dùng substitution để tự sửa dữ liệu sai mà người dùng không biết trong một kiểm soát cần họ chịu trách nhiệm lựa chọn. Nếu chọn sai cost center phải bị trả lại, dùng validation phù hợp thay vì tự chuyển về một cost center khác rồi báo post thành công.

## 3. Xác định nền tảng và công cụ được hỗ trợ

### 3.1. Giải pháp cổ điển

Trên ECC hoặc các môi trường S/4HANA on-premise/Private Edition hỗ trợ giải pháp cổ điển, các điểm thường gặp là GGB0 để duy trì validation, GGB1 để duy trì substitution và các hoạt động assignment/activation FI như OB28, OBBH. Phải xác nhận đúng application area, callup point, quyền và release của hệ.

Không coi việc mở được một transaction là bằng chứng mọi field trong chứng từ đều được thay. Application và callup point quyết định dữ liệu được cung cấp cùng field được phát hành cho rule.

### 3.2. App rule theo context và event

Các môi trường S/4HANA có thể cung cấp Manage Substitution/Validation Rules, App ID F4406, với các biến thể theo lĩnh vực. Đối với G/L, cần chọn đúng biến thể **Journal Entries**, không chọn Group Journal Entries hoặc rule của Asset Master Data chỉ vì tên app gần giống.

Business context quyết định tập field/chức năng; event xác định nơi và thời điểm rule chạy. SAP định nghĩa các context được hỗ trợ; người dùng không tự tạo một context bất kỳ để đọc toàn bộ ERP. Tham khảo [SAP Help: Manage Substitution/Validation Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/90c07e91c7a64f328be3fd6b48955b13/5c8c2825535f4e3aa9b7f716a0085221.html?locale=en-US).

| Khía cạnh | Giải pháp cổ điển | App context/event |
|---|---|---|
| Phạm vi chọn đầu tiên | Application area và callup point | Business context và event |
| Cách tổ chức | Validation/substitution có các step | Rule với precondition và phần kiểm tra/thay thế |
| Activation | Assignment theo tổ chức/callup point và mức hoạt động | Trạng thái active cùng cơ chế vận hành của app |
| Field có thể dùng | Theo boolean class/application/callup point | Theo context, event và quyền substitute |
| Phân tích | Công cụ test/trace được giải pháp hỗ trợ | Show Script, Analyze Rules, log nếu được hỗ trợ |
| Chuyển nội dung | Theo đối tượng và workflow của landscape | Theo cơ chế rule/app của nền tảng |

Bảng là ánh xạ khái niệm, không khẳng định hai công cụ có cùng chức năng. Trên một release on-premise có thể có cả hai giải pháp với phạm vi khác nhau; phải chọn theo yêu cầu và tránh tạo hai rule trùng kiểm soát.

Trong Public Edition, không mang nguyên hướng dẫn GGB0/GGB1 hoặc user exit cổ điển vào thao tác. Dùng app, activity hoặc extensibility point được cung cấp và xác nhận giới hạn trước khi nhận triển khai.

## 4. Chọn đúng cấp dữ liệu và thời điểm chạy

### 4.1. Header, item và toàn chứng từ

Yêu cầu header như kiểm tra reference không nên được thiết kế thành rule giả định mọi item đều có field đó giống nhau. Yêu cầu một item cần account/cost center phải chọn ngữ cảnh có dữ liệu item. Yêu cầu so sánh hai dòng khác nhau cần khả năng đọc toàn chứng từ hoặc cơ chế được hỗ trợ riêng.

Trong FI cổ điển có các callup point quen thuộc ở document header, document line và complete document. Chọn complete document không có nghĩa mọi field đều substitutable tại đó. Công cụ có thể cho kiểm tra ở một cấp nhưng không cho thay field tương ứng.

Không suy rằng việc một field xuất hiện trong danh sách điều kiện cho phép dùng nó làm target substitution. **Đọc được** và **được sửa** là hai quyền chức năng khác nhau.

### 4.2. Các context G/L cần nhận diện

Một số context thường gặp của app rule là Journal Entry, Journal Entry Item và Coding Block. Phải đọc tài liệu của đúng release để xác nhận field và ràng buộc.

Ví dụ, DocumentItemText là target của Journal Entry Item trong tài liệu được dẫn; Coding Block có các giới hạn riêng với account type và real account assignment. CostCenter không được tùy ý ghi đè. Tham khảo [SAP Help: Rules for Substitution/Validation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/8837a41d09744bf7963720c41c9f5b83.html).

| Câu hỏi thiết kế | Cần xác nhận |
|---|---|
| Field có xuất hiện trong precondition không? | Đúng context/event và ý nghĩa giá trị |
| Field có được validate không? | Tập field/function và operator được hỗ trợ |
| Field có là target không? | Danh sách substitutable fields |
| Có được overwrite không? | Giới hạn của field, không chỉ checkbox người dùng chọn |
| Dữ liệu nguồn đã sẵn sàng chưa? | Thời điểm ứng dụng tạo hoặc cập nhật field |
| Rule áp dụng cho luồng nào? | Manual, giao dịch nguồn, API hoặc interface cụ thể |

Nếu yêu cầu cần lấy một thuộc tính từ dòng đối ứng để gán cho dòng chi phí, không giả định rule item có thể đọc mọi dòng. SAP KBA nêu rule của app có phạm vi header/item riêng và hướng tiếp cận khác khi cần toàn chứng từ. Xem [SAP KBA 3620938: Assign an attribute of one journal entry item to another](https://userapps.support.sap.com/sap/support/knowledge/en/3620938).

Điều đó không phải giấy phép dùng bất kỳ BAdI nào cho mọi hệ. Nếu không thể đáp ứng bằng cấu hình rule, Functional cần ghi rõ khoảng trống, đầu vào/đầu ra và chuyển đánh giá kỹ thuật đúng extensibility point được hỗ trợ.

### 4.3. Không dùng transaction code làm bộ lọc chung cho mọi nguồn

Rule dựa vào một transaction code có thể chỉ tác động luồng SAP GUI và bỏ sót Fiori, job hoặc API. Nếu dùng field nguồn giao dịch, phải xác nhận giá trị thực tế ở mỗi kênh, không suy từ tên app.

Ưu tiên điều kiện nghiệp vụ ổn định như company code, account và thuộc tính nghiệp vụ được cung cấp đúng lúc. Nếu cần phân biệt nguồn, chọn field được hỗ trợ và chứng minh bằng test; không bịa mã nguồn hoặc business transaction type.

Một event cũng không bao phủ mọi interface. Chẳng hạn ABTI có event riêng cho Journal Entry Item in ABTI; tài liệu SAP nêu event Journal Entry Item thông thường không được dùng trong luồng đó. Xem [SAP Help: Accounting Business Transaction Interface](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5c07a862fbd64e82be9c8abc652542f7.html?locale=en-US&source=productlink-webassistant).

## 5. Viết đặc tả rule trước khi cấu hình

Một đặc tả gọn cần đủ để người khác cài đặt và kiểm thử mà không đoán ý người yêu cầu.

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Mã và mục đích | Yêu cầu nghiệp vụ cụ thể |
| Phạm vi | Company code, account, loại đối tượng và nguồn được chấp nhận |
| Loại rule | Validation hay substitution |
| Công cụ | Edition/release, app hoặc giải pháp cổ điển |
| Điểm chạy | Context/event hoặc application area/callup point |
| Precondition | Điều kiện xác định khi rule có tác động |
| Logic | Check hoặc target/source/substitution type |
| Phản ứng | Error/Warning hoặc chính sách overwrite |
| Dữ liệu phụ thuộc | Master data, hierarchy, lookup, custom field nếu có |
| Ngoại lệ | Được miễn khi nào, lý do và cách nhận diện |
| Bằng chứng | Test, log, chứng từ và giá trị cuối |

Viết điều kiện bằng logic có dấu ngoặc rõ. Ví dụ:

    Phạm vi = (CompanyCode = V100) AND (GLAccount = 642100)

    Giá trị được phép = (CostCenter = C1001) OR (CostCenter = C1002)

Không viết check thành “CostCenter khác C1001 OR khác C1002”. Biểu thức đó đúng với hầu như mọi giá trị, vì một mã không thể đồng thời bằng cả hai mã khác nhau. Muốn loại trừ cả hai giá trị phải dùng logic tương ứng với mục tiêu, không thay AND/OR theo cảm tính.

Trong app rule, nhiều dòng điều kiện có cách ghép theo field/operator của công cụ. Đọc biểu thức được tạo bằng Show Script khi có hỗ trợ; không suy bố cục hai dòng trên màn hình luôn là AND. Quy trình tạo validation và logic filter được SAP mô tả tại [Create Validation Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6f70d5966f2b492ea7378cd1da305f42/2447037c6bd54e7796d11d9743c84996.html?locale=zh-CNversion%3D2208.503).

Nếu dùng khoảng account, phải kiểm tra quy tắc số/chuỗi của công cụ và các account thực tế nằm trong khoảng. Không đặt khoảng 600000–699999 chỉ vì yêu cầu ban đầu nói một account 642100.

## 6. Chọn Error hay Warning và thiết kế thông báo

Error ngăn hoàn tất posting khi vi phạm theo cơ chế được hỗ trợ. Warning cảnh báo nhưng không bảo đảm chặn. Nếu yêu cầu nói “không được hạch toán”, chọn Warning rồi ghi “đã kiểm soát bắt buộc” là sai tiêu chí nghiệm thu.

Thông báo nên nêu đối tượng, điều kiện cần sửa và người dùng phải làm gì. Ví dụ: “Tài khoản 642100 tại V100 chỉ chấp nhận C1001 hoặc C1002; kiểm tra cost center của dòng.” Không dùng thông báo chung “Dữ liệu sai” hoặc hiển thị tên kỹ thuật mà người dùng không hiểu.

SAP cho phép chọn mức Error/Warning cùng message phù hợp; custom message có điều kiện công cụ và landscape riêng. Xem [Setting Up Messages for Validation Rules](https://help.sap.com/docs/sap_s4hana_cloud/a376cd9ea00d476b96f18dea1247e6a5/ac7785b7870344a8998c8492c0cd5c3d.html).

Message class/number và bản dịch là đối tượng cần quản lý theo giải pháp. Không giả định có thể tạo message tự do ngay trong mọi ô value help. Nếu cần custom message qua ADT hoặc cơ chế kỹ thuật, chuẩn bị nó như một phụ thuộc riêng.

Substitution thường thay giá trị mà không có thông báo validation cho người nhập. Vì vậy, kiểm tra và tài liệu sử dụng phải giải thích dữ liệu nào có thể được suy dẫn. Không dựa vào sự im lặng của màn hình để kết luận rule không chạy.

## 7. Thiết lập bằng giải pháp cổ điển khi được hỗ trợ

Đối với validation FI cổ điển:

1. Chọn application area FI và callup point có dữ liệu cần dùng.
2. Kiểm tra validation hiện có ở tổ chức/callup point đó.
3. Thêm step có prerequisite, check và message theo thiết kế.
4. Kiểm tra cú pháp và tham chiếu sets/fields/messages.
5. Gán đúng tổ chức và activation theo workflow.
6. Test đúng kênh giao dịch, đọc trace/test result nếu công cụ hỗ trợ.
7. Ghi nhận và chuyển đủ các thành phần liên quan.

Đối với substitution, xác định target được phát hành, prerequisite và giá trị thay. Không thêm một field bị loại khỏi danh sách bằng cách sửa cấu hình kỹ thuật hoặc bảng kiểm soát để ép công cụ cho phép.

Trong giải pháp cổ điển, activation level có thể phân biệt dialog/batch. Phải đọc help và kiểm tra assignment hiện hữu; không chọn mức chỉ chạy dialog rồi kết luận mọi job đã được kiểm soát. Tạo mới một validation cũng không có nghĩa nó thay toàn bộ validation đang được dùng.

Nếu một validation gồm nhiều step, ghi thứ tự và tác động từng step. Nếu dùng sets, quy tắc chung hoặc exit, chúng là phụ thuộc cần đưa vào hồ sơ; không chỉ ghi tên validation ở lớp ngoài.

Các thao tác generation, technical exit hoặc code nếu thực sự cần phải được đánh giá theo hướng dẫn của release và vai trò kỹ thuật. Functional cần làm đặc tả rõ và kiểm thử, không sử dụng thao tác kỹ thuật như cách vượt giới hạn field.

## 8. Thiết lập bằng app context/event

Một quy trình điển hình trong Manage Substitution/Validation Rules:

1. Mở đúng app variant và đúng tenant cấu hình.
2. Chọn Create Rule, context, event và rule type theo đặc tả.
3. Nhập tên, mô tả cùng mức kiểm soát nếu là validation.
4. Nhập precondition rõ phạm vi.
5. Nhập check hoặc target/source/substitution type.
6. Xác nhận chính sách Overwrite của từng target và giới hạn hệ thống.
7. Save, xem biểu thức và kiểm tra lỗi.
8. Xem các rule cùng event/field để phát hiện chồng lấn.
9. Activate đúng phiên bản rồi test runtime.

Các loại substitution có thể gồm constant, field/function, clear hoặc table lookup tùy công cụ. Overwrite cho phép thay giá trị đã có chỉ khi context/field cho phép; checkbox bị khóa không được coi là lỗi giao diện cần vượt. Tham khảo [SAP Help: Create Substitution Rules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/b53f0144174b4ff180cecb909f430b55.html?locale=en-US&version=LATEST).

Save không đồng nghĩa active. Khi sửa rule active, có thể tồn tại draft trong khi phiên bản active cũ vẫn được thực thi. Cần ghi rule/version đang chạy và trạng thái draft; không dùng ảnh draft để giải thích kết quả của bản active.

SAP mô tả trạng thái New, Active, draft sửa và Disable tại [Change Rules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/7473bffbcd7849ec89a73a5da35e2ac0.html). Khi áp dụng cho hệ thực tế, đối chiếu app variant và release tương ứng.

Nếu dùng lookup hoặc hierarchy, kiểm tra đủ dữ liệu, hiệu lực và ngữ nghĩa “không tìm thấy”. Một rule được activate thành công chưa chứng minh dữ liệu tham chiếu đã có ở Test/Production.

## 9. Ví dụ đầy đủ: kiểm tra cost center và điền diễn giải mặc định

### 9.1. Bối cảnh và điều kiện của bài

Đây là thiết kế học tập trên một môi trường S/4HANA cung cấp app Journal Entries với các field cần thiết được xác nhận trong đúng context/event. Các mã, rule và số liệu là minh họa; chưa có thao tác cấu hình hoặc posting nào được thực hiện trong bài viết.

Dữ kiện:

- Company code V100 sử dụng G/L chi phí 642100.
- Account 642100 của phạm vi này chỉ dành cho nhóm nghiệp vụ chi phí văn phòng ghi vào cost center.
- C1001 và C1002 là hai cost center được phép cho account đó.
- C1099 tồn tại, còn hiệu lực tại V100 nhưng không được phép theo yêu cầu riêng.
- Account đối ứng 338800 là balance sheet account được phép post theo ca.
- G/L master, đối tượng CO, quyền và kỳ đều được chuẩn bị hợp lệ.
- Text trên dòng có thể được để trống khi đi vào event; không có field status chặn trước làm ca không đến được rule.
- Không có default hoặc rule khác tự đổi cost center trong ca ban đầu.

Thiết kế này không áp cho mọi chi phí, order hoặc WBS. Nếu account được dùng cho luồng hợp lệ ghi vào đối tượng CO khác, cần điều chỉnh phạm vi hoặc thiết kế rule trước khi triển khai.

### 9.2. Hai rule độc lập

| Mã minh họa | Loại | Phạm vi | Hành vi được yêu cầu |
|---|---|---|---|
| ZV_OFFICE_CC | Validation | V100 và G/L 642100 | Cost center phải là C1001 hoặc C1002; sai thì Error |
| ZS_OFFICE_TEXT | Substitution | V100, G/L 642100 và Item Text trống | Điền “Chi phí văn phòng”; không ghi đè text có sẵn |

Cả hai dùng context/event Journal Entry Item trong phương án app, sau khi xác nhận CompanyCode, GLAccount, CostCenter và DocumentItemText được dùng đúng vai trò. Không điền tên kỹ thuật từ bảng này vào một tool khác nếu chưa ánh xạ field thực tế.

Biểu thức nghiệp vụ cho validation:

    PRECONDITION:
      CompanyCode = V100
      AND GLAccount = 642100

    CHECK:
      CostCenter = C1001
      OR CostCenter = C1002

    ON FAILURE:
      Error, thông báo nêu account, phạm vi và lựa chọn hợp lệ

Biểu thức nghiệp vụ cho substitution:

    PRECONDITION:
      CompanyCode = V100
      AND GLAccount = 642100
      AND DocumentItemText is empty

    ACTION:
      DocumentItemText := "Chi phí văn phòng"

    OVERWRITE:
      Không ghi đè giá trị đã có

Đây là mô tả logic để cấu hình bằng editor, không phải code ABAP hoặc câu lệnh có thể chạy trực tiếp.

Hai rule không cần dựa vào thứ tự giữa chúng: validation kiểm tra cost center; substitution xử lý text. Nếu substitution đã tạo text nhưng validation sau đó chặn posting, giá trị trong bước xử lý hoặc log không chứng minh chứng từ đã được post.

### 9.3. Bảng cấu hình cần đọc lại

| Nội dung | Giá trị mong đợi |
|---|---|
| App variant | Journal Entries, đúng môi trường được giao |
| Context/event hai rule | Journal Entry Item của ca |
| Precondition validation | Chỉ V100/642100 |
| Check validation | Hai cost center được phép, ghép OR đúng |
| Control level | Error |
| Target substitution | DocumentItemText |
| Điều kiện text | Is empty |
| Source | Constant đã được chấp nhận |
| Overwrite | Không |
| Trạng thái runtime | Active đúng phiên bản |
| Rule chồng lấn | Đã kiểm tra các rule cùng event/field |

Không kết luận công cụ hỗ trợ từ việc đọc một tài liệu về release khác. Nếu value help không có field hoặc thao tác, dừng phần phụ thuộc và ghi rõ điểm chưa hỗ trợ; vẫn có thể hoàn thiện đặc tả cùng test trên giấy để bàn giao.

### 9.4. Ca dương tính FI–CO

Chứng từ giả định:

| Dòng | G/L | Nợ | Có | Cost center | Item Text đầu vào |
|---|---|---:|---:|---|---|
| 1 | 642100 | 1.200.000 | 0 | C1001 | Trống |
| 2 | 338800 | 0 | 1.200.000 | Không thuộc yêu cầu chi phí của dòng 1 | Đối ứng test |

Kết quả dự kiến:

- Precondition của hai rule khớp dòng 1, không khớp account dòng 2.
- Validation chấp nhận C1001.
- Substitution điền text mặc định trên dòng 1.
- Chứng từ post tại V100, tổng Nợ/Có bằng 1.200.000 VND.
- Dòng FI cùng chi phí CO thể hiện C1001 và số tiền phù hợp.
- Dòng đối ứng không bị đổi text bởi ZS_OFFICE_TEXT.

Bỏ qua thuế, ngoại tệ và phụ phí. Tài khoản minh họa không phải danh mục pháp định. Khi thực hiện thật, cần số chứng từ, ngày, company code, dòng và giá trị cuối; ảnh màn hình trước Post không thay cho readback chứng từ.

### 9.5. Bộ ca kiểm thử tối thiểu

| Ca | Đầu vào khác | Kết quả dự kiến của hai rule |
|---|---|---|
| T1 | C1001, Text trống | Validation đạt, text được điền |
| T2 | C1002, Text “Hồ sơ VP-025” | Validation đạt, giữ nguyên text |
| T3 | C1099 hợp lệ master nhưng ngoài danh sách | Error của validation, không hoàn tất posting |
| T4 | V200/account tương đương, dữ liệu hợp lệ riêng | Rule V100 không áp dụng |
| T5 | V100/G/L khác, dữ liệu hợp lệ | Không bị rule 642100 tác động |
| T6 | V100/642100, Cost Center trống | Không đạt điều kiện nghiệp vụ; xác định rule/kiểm tra chuẩn phát hiện |
| T7 | T1 nhưng rule chỉ có draft sửa chưa active | Xác định phiên bản active thực sự, không kỳ vọng draft chạy |

T3 quan trọng vì C1099 tồn tại và hợp lệ về master data; lỗi thể hiện quyết định nghiệp vụ bổ sung, không chỉ lỗi mã không tồn tại. Với T6, lỗi CO chuẩn có thể xảy ra trước khi đủ bằng chứng về validation riêng; dùng log để xác định rule đã được gọi chưa.

T4 không khẳng định V200 không cần cost center. Nó chỉ kiểm tra precondition V100 không áp sai; V200 vẫn phải đáp ứng các kiểm tra chuẩn và rule khác của mình.

T2 là bằng chứng chính sách không ghi đè. Chỉ test text trống không chứng minh dữ liệu đã có được bảo toàn.

T7 là ca chẩn đoán trạng thái, không yêu cầu cố ý để draft lỗi trong một release Production. Có thể thực hiện trong lab được quản lý hoặc phân tích trên giấy.

## 10. Trường hợp cần suy dẫn cost center: giới hạn cần giữ

Một yêu cầu khác có thể nói: “khi thiếu đối tượng CO cho account chuyên dụng, dùng C1001 làm default”. Trước khi chọn substitution, xem có cơ chế default account assignment chuẩn phù hợp hay không. Không tạo nhiều nơi cùng suy dẫn một giá trị mà không biết thứ tự.

Trong app Coding Block, cost center có ràng buộc đặc biệt: chỉ có thể được điền khi trống, khi account assignment cần thiết và theo các account type được hỗ trợ; không tùy ý overwrite một real assignment đã có. Đây là giới hạn tại [Rules for Substitution/Validation — Coding Block](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/8837a41d09744bf7963720c41c9f5b83.html).

Các câu hỏi phải giải quyết:

- Có phải account chỉ dành cho một nhóm chi phí mà C1001 thực sự là nơi chịu trách nhiệm?
- Đã có order/WBS hoặc real assignment khác từ nguồn chưa?
- Default có áp dụng hợp lệ cho manual, invoice và goods movement cùng lúc không?
- Có ngày hiệu lực, valuation area hoặc điều kiện khác cần xét không?
- Rule có được phép đọc điều kiện và điền CostCenter tại event đó không?
- Nếu C1001 hết hiệu lực hoặc không còn được phép, giao dịch phải được xử lý thế nào?

Không sử dụng substitution để đổi mọi C1099 thành C1001. Nếu C1099 là giá trị bị chọn sai, validation có thể phù hợp để người tạo sửa. Một default cho field trống và một quy tắc sửa lựa chọn đã có là hai yêu cầu khác nhau.

Nếu target không có trong danh sách được phát hành, không thêm nó bằng cách sửa bảng loại trừ hay code không được hỗ trợ. Functional cần ghi giới hạn cùng phương án được phép như sửa master data, default chuẩn hoặc extensibility được đánh giá riêng.

## 11. Kiểm tra rule chồng lấn và thứ tự thực thi

Một rule đúng khi đứng riêng vẫn có thể sai khi chạy cùng các rule khác. Ví dụ:

- Rule A điền Item Text khi trống.
- Rule B luôn ghi đè Item Text.
- Validation C kiểm tra format của Item Text.

T1 có thể cho kết quả khác khi A chạy riêng với khi A/B/C cùng active. Không đặt tên “01”, “02” rồi mặc định đó là thứ tự duy nhất của mọi framework.

Trong app rule, Analyze Rules cho biết thứ tự các rule enabled theo event và cảnh báo/xung đột. SAP nêu rule ghi dữ liệu thường được chạy trước rule đọc dữ liệu đó; rule độc lập không có thứ tự được đảm bảo theo ý người dùng, và phụ thuộc vòng có thể gây lỗi. Xem [SAP Help: Display Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/cf401f4120f64356a01d4092ea7beba7.html).

Tài liệu cũng mô tả trường hợp nhiều rule ghi cùng field có thứ tự theo tên. Không dùng chi tiết này làm cách giải quyết xung đột nghiệp vụ mặc định. Trước hết nên tách precondition, xác định chủ sở hữu hoặc hợp nhất logic để cùng một dữ liệu không bị nhiều rule thay trái ý.

Với giải pháp cổ điển, đánh giá thứ tự step cùng điểm gọi và các cơ chế khác của ứng dụng. Không suy ra thứ tự giữa rule cổ điển, rule app, BAdI, default và logic tích hợp từ một quy tắc của riêng app.

Một kiểm tra chồng lấn cần liệt kê field đọc/ghi:

| Rule | Field đọc | Field ghi | Phạm vi giao nhau |
|---|---|---|---|
| ZV_OFFICE_CC | CompanyCode, GLAccount, CostCenter | Không | Account 642100 tại V100 |
| ZS_OFFICE_TEXT | CompanyCode, GLAccount, DocumentItemText | DocumentItemText | Cùng phạm vi, chỉ text trống |
| Rule khác nếu có | Ghi thực tế | Ghi thực tế | Cần đánh giá trước activation |

Activation kiểm tra một rule không thay phân tích tập rule. Phải chạy Analyze Rules hoặc cơ chế tương ứng và test kết hợp, thay vì chỉ kiểm tra cú pháp.

## 12. Dữ liệu lookup và hierarchy là phụ thuộc nghiệp vụ

Khi danh sách được phép lớn hoặc thay đổi theo thời gian, có thể dùng hierarchy hoặc table lookup nếu tool/context hỗ trợ. Không chuyển một danh sách động vào hàng trăm điều kiện constant mà không có người quản lý.

Nếu dùng lookup, xác định key, giá trị trả về, hiệu lực và cách xử lý khi không có hoặc có nhiều dòng. SAP mô tả no-match, empty result và chọn kết quả theo key trong [SAP Help: Table Lookup](https://help.sap.com/docs/PRODUCT_ID/848f8ce21bcd4f67bce77494799e2257/a4a67e1643c445409cb624e819681de6.html).

Không dựa vào việc công cụ chọn một dòng đầu để chấp nhận dữ liệu mapping mơ hồ. Yêu cầu nghiệp vụ nên có một kết quả rõ cho một tổ hợp điều kiện; nếu hiệu lực chồng lấn, xử lý dữ liệu tham chiếu.

Bộ test cần có:

- Khớp một mapping đúng.
- Không có mapping.
- Mapping hết hiệu lực hoặc chưa hiệu lực nếu thiết kế có ngày.
- Dữ liệu trùng/không rõ kết quả.
- Mapping đã được chuyển tới đích chưa.
- Giá trị trả về có hợp lệ ở company code và ngày posting không.

Hierarchy cũng có chart of accounts, controlling area hoặc validity theo loại đối tượng. Có hierarchy cùng tên ở nơi khác không chứng minh rule đang dùng đúng tập giá trị.

Rule active mà Test thiếu lookup không phải cùng cấu hình hoàn chỉnh như nguồn. Gói chuyển phải theo dõi cả rule và dữ liệu tham chiếu bằng cơ chế tương ứng.

## 13. Kiểm chứng với nguồn tích hợp và đối chiếu liên phân hệ

### 13.1. Một ca mua hàng tiêu dùng có account assignment

Tiếp tục quy tắc validation của ví dụ nhưng dùng nguồn MM đã được xác nhận gọi đúng event. Account 642100 chỉ dùng cho phạm vi cost center đã nêu.

Giả định ca riêng:

- PO tiêu dùng trực tiếp có account assignment C1002.
- Mua 4 đơn vị × 300.000 VND = 1.200.000 VND.
- Goods receipt có giá trị, nhận đủ; invoice cùng quantity/giá.
- Bỏ qua thuế, ngoại tệ, phụ phí và chênh lệch.
- Cấu hình account determination cùng tài khoản GR/IR và supplier đã đúng.
- Nguồn được phép truyền Text; kiểm tra riêng nó trống hay đã có khi event chạy.

| Điểm kiểm tra | Giá trị cần xác nhận |
|---|---|
| PO/item | G/L 642100, Cost Center C1002, company code V100 |
| Event input | Các field rule đọc đã có đúng giá trị |
| Validation | Chấp nhận C1002 |
| Substitution | Chỉ điền Item Text nếu input thực sự trống |
| FI từ goods receipt | Nợ chi phí C1002, Có GR/IR: 1.200.000 VND theo giả định |
| Invoice | Nợ GR/IR, Có công nợ nhà cung cấp: 1.200.000 VND |
| CO | Chi phí nhận tại C1002 đúng 1.200.000 VND |

Đây là ca có điều kiện rõ, không phải sơ đồ cho mọi loại PO, service hoặc goods receipt. Nguồn MM có thể đã truyền text; khi đó text được giữ là kết quả đúng của chính sách không overwrite.

### 13.2. Ca âm tính phải đến được lớp rule cần kiểm chứng

Muốn chứng minh validation riêng chặn C1099, cần dữ liệu C1099 hợp lệ theo kiểm tra chuẩn và giao dịch được phép đến event; nếu PO bị chặn ngay bởi điều kiện khác, đó không phải bằng chứng FI validation đã hoạt động.

Khi lỗi ở điểm post tích hợp, xác nhận trạng thái chứng từ nguồn và follow-on bằng công cụ của ứng dụng. Không chỉ xem có/không có số FI rồi suy mọi bước trước đó đã rollback hoặc chưa lưu. Một số bước quy trình có thể đã hoàn tất trước khi follow-on lỗi.

Kết quả phải giữ nhất quán giữa PO, material/service document, invoice, FI và CO trong phạm vi ca. Đặc biệt, substitution không nên khiến journal entry mang cost center khác chứng từ nguồn một cách không được thiết kế.

### 13.3. Mở rộng hồi quy theo nơi dùng

Nếu rule phạm vi chỉ company code/account, nó có thể tác động nhiều nguồn cùng ghi account đó. Tùy scope, cần đánh giá manual FI, supplier invoice, goods movement, billing SD, posting PP/CO, job và API.

Không dùng rule lọc theo người test để có một bản demo đẹp rồi kết luận kiểm soát nghiệp vụ hoàn tất. User có thể chỉ là phạm vi logging; nếu thật sự dùng user như điều kiện nghiệp vụ, cần lý do và kiểm tra các tài khoản chạy tự động.

Một giao dịch không tạo G/L account trong phạm vi không phải bằng chứng rule không hỗ trợ nguồn đó. Phải xem đúng account, dòng và event input. Ngược lại, thành công ở manual FI không chứng minh mọi interface đều gọi cùng event.

## 14. Dùng log để giải thích kết quả

Khi có hỗ trợ, bật logging có giới hạn theo event, user và khoảng thời gian test. Set Substitution/Validation Logs, App ID F4945, cho phép chọn các thông số này. Không để một thiết lập ghi toàn bộ người dùng vô thời hạn chỉ để phục vụ một ca nhỏ. Xem [SAP Help: Set Substitution/Validation Logs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/6b93694bf63b4847807a018353f1a832.html).

Trong Substitution/Validation Logs, App ID F4886, có thể xem event, nội dung xử lý, precondition và kết quả rule theo khả năng của công cụ. Log giúp phân biệt các trạng thái. Tham khảo [SAP Help: Substitution/Validation Logs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/93bd0b1e72ca4cbcbfb942d4497529f7/83543fe584d64ee9b67d099e0482c80c.html).

| Bằng chứng | Kết luận có thể đưa ra |
|---|---|
| Không có log phù hợp | Kiểm tra logging/user/time/event trước; chưa đủ nói rule không chạy |
| Event có nhưng không có rule dự kiến | Xem trạng thái active, event, phiên bản và scope công cụ |
| Rule có, precondition sai | Rule được đánh giá nhưng không áp dụng cho dữ liệu đó |
| Precondition đúng, validation sai | Rule phát hiện vi phạm theo logic đã chạy |
| Substitution thực hiện | Có thay đổi ở bước xử lý; còn phải đọc giá trị cuối |
| Rule đạt nhưng posting lỗi khác | Kiểm tra lớp khác; không quy lỗi về rule đã đạt |
| Log nguồn đúng, journal cuối khác | Tìm rule/logic hoặc bước sau đã thay tiếp |

Một số dòng log thể hiện dữ liệu xử lý kỹ thuật hoặc trung gian. Cần liên kết chúng với đúng ca và journal entry cuối; không sao chép một dòng log rời để chứng minh toàn bộ quy trình.

Trên giải pháp cổ điển, dùng test/trace được framework và ứng dụng cung cấp, theo quyền được giao. Không coi app log F4886 là công cụ tự động bao phủ mọi validation GGB0/GGB1 hoặc mọi BAdI.

Hồ sơ ghi: event/callup point, user chạy thực tế, thời điểm, ID rule/version, input quan trọng, kết quả và chứng từ. Nếu job chạy dưới technical user, lọc theo user của job thay vì người đã bấm lịch.

## 15. Activation, transport và thay đổi sau kiểm thử

Một rule chỉ Save nhưng chưa active không có cùng trạng thái với rule runtime. Một rule active ở Development cũng chưa chứng minh đang active cùng nội dung ở Test.

Trong app của Public Edition, SAP hướng dẫn chuyển rule qua Export Software Collection với item type Financial Substitution and Validation, rồi Import Collection theo landscape. Rule còn draft không được export theo quy trình được mô tả; cần xử lý draft trước. Xem [SAP Help: Transport Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b6e2eace91264fdf83c9b191537964ac.html).

Đây là cơ chế của loại rule này, không phải kết luận mọi business configuration đều đi trong software collection. Nếu rule cổ điển dùng CTS, theo dõi đầy đủ step, sets, messages, assignment/activation và phụ thuộc theo công cụ thực tế; không export nó bằng một item type không tương ứng.

Danh sách trước bàn giao:

| Mục | Bằng chứng |
|---|---|
| Nội dung | Precondition, check/action và overwrite đúng đặc tả |
| Trạng thái | Active đúng bản; draft được xác định/xử lý |
| Quyền | Người cấu hình, người test và người chuyển có đúng nhiệm vụ |
| Phụ thuộc | Message, lookup/hierarchy, custom field/function và dữ liệu liên quan |
| Xung đột | Tập rule đã được phân tích theo event/field |
| Đích | Đúng system/client/tenant, đúng version đã import |
| Functional | Ca đúng, ca sai, ca ngoài phạm vi, giữ giá trị có sẵn và nguồn tích hợp |
| Vận hành | Người xử lý lỗi, theo dõi và phương án sửa/tạm dừng được hỗ trợ |

Nếu đổi rule sau test, xác định ca cần chạy lại theo phần thay đổi. Không dùng kết quả T1 của phiên bản cũ làm bằng chứng cho bản đã mở rộng thêm company code hoặc bật overwrite.

Tắt rule không sửa các chứng từ đã post theo rule đó. Một substitution mới cũng không tự chạy ngược trên toàn bộ lịch sử. Nếu cần sửa dữ liệu đã ghi nhận, phải đánh giá quy trình điều chỉnh/đảo/realignment được hỗ trợ cho đối tượng cụ thể; không sửa trực tiếp bảng chứng từ.

## 16. Xử lý khi công cụ không đủ phạm vi

Cụm “khi công cụ và phạm vi cho phép” phải trở thành một điểm kiểm tra thực, không chỉ một câu lưu ý.

| Giới hạn được phát hiện | Cách tiếp tục phù hợp |
|---|---|
| Không có field trong context | Xem context/event khác có đúng nghiệp vụ không |
| Có field để đọc nhưng không làm target | Giữ validation nếu đáp ứng; đánh giá cơ chế suy dẫn được hỗ trợ |
| Target không được overwrite | Thiết kế fill-empty hoặc trả lỗi thay vì ép thay |
| Cần đọc nhiều item nhưng rule chỉ xử lý một item | Đánh giá công cụ toàn chứng từ hoặc extensibility point đúng phạm vi |
| Dữ liệu nguồn chưa có ở thời điểm rule | Chuyển kiểm tra tới điểm phù hợp hoặc sửa thiết kế nguồn |
| Không hỗ trợ nguồn/API cần dùng | Đánh giá event/interface được hỗ trợ; ghi rõ khoảng trống |
| Rule lookup thiếu dữ liệu | Chuẩn bị dữ liệu và kiểm tra fail/no-match, không dùng constant chung để che |
| Hai cơ chế cùng thay field | Chọn chủ sở hữu logic, giảm chồng lấn rồi test |

Nếu cần BAdI/custom function, Functional bàn giao đặc tả field vào/ra, điều kiện, phản ứng, overwrite và test cho người kỹ thuật. Việc đó không tự động được coi là mở rộng đã được duyệt hoặc đã hỗ trợ trên mọi edition.

Không bỏ cơ chế bảo vệ field, chỉnh bảng framework hoặc sửa chứng từ trực tiếp để đạt kết quả bề ngoài. Nếu không có phương án phù hợp trong phạm vi hiện tại, kết luận rõ “chưa đáp ứng bằng công cụ được cấp”, cùng lựa chọn tiếp theo và phần đã kiểm chứng.

## 17. Bài tập thực hành độc lập

### Đề bài

Một dự án có app Manage Substitution/Validation Rules – Journal Entries. Nhóm cần kiểm soát company code A100, account chi phí 650100:

- Chỉ cho phép Cost Center A01 hoặc A02.
- Nếu Item Text trống, điền “Chi phí hỗ trợ”.
- Nếu đã có Item Text, giữ nguyên.
- Không được thay một cost center đã được nguồn cung cấp.

Các field và thao tác cần cho hai rule chính đã được xác nhận có trong đúng context/event. A01, A02, A99 đều là master data hợp lệ tại ngày test; A99 không được phép theo yêu cầu riêng.

Nhóm đang làm như sau:

1. Validation chọn Control Level Warning.
2. Precondition chỉ có account, không có company code.
3. Check viết “CostCenter khác A01 OR khác A02”.
4. Substitution có target Item Text và bật Overwrite.
5. Bản active có text “Chi phí cũ”; người dùng sửa draft thành “Chi phí hỗ trợ” rồi chưa activate.
6. Chỉ test một chứng từ A100/650100, A01, text trống; posting thành công.
7. Logging chỉ bật cho người cấu hình, nhưng ca chạy dưới technical user của job.
8. Nhóm kết luận rule đã đạt và muốn thêm substitution ghi đè mọi A99 về A01.

Hãy thực hiện trên giấy:

- Chỉ ra từng điểm chưa phù hợp và cách sửa đặc tả.
- Viết lại logic hai rule bằng ngôn ngữ nghiệp vụ hoặc pseudocode.
- Lập ít nhất năm ca test phân biệt phạm vi, check, overwrite và active/draft.
- Nêu dữ liệu log/chứng từ cần có.
- Đánh giá đề nghị đổi A99 tự động về A01.

Bài phụ độc lập: rule manual FI hoạt động nhưng nguồn ABTI không có log ở event Journal Entry Item. Người test đề nghị xóa validation để job chạy được. Hãy nêu cách điều tra trước khi kết luận và điểm cần xác nhận của công cụ.

### Gợi ý tự đối chiếu

Warning không đáp ứng yêu cầu chặn. Precondition thiếu A100 có thể tác động các company code khác. Check “khác A01 OR khác A02” không biểu đạt danh sách cho phép; check đúng là bằng A01 hoặc bằng A02 trong phạm vi A100/650100.

Substitution phải chỉ điền khi trống và không overwrite. Bản active vẫn có thể đang chạy text cũ dù draft đã sửa; cần xác nhận, activate đúng phiên bản và test lại. Posting thành công với một ca hợp lệ không chứng minh rule chặn được ca sai.

Các ca tối thiểu gồm: A01/text trống; A02/text đã có; A99 hợp lệ nhưng bị cấm; company code khác; account khác; thêm ca active/draft nếu đang chẩn đoán phiên bản. Với A99 phải thấy lỗi riêng ngăn posting khi các điều kiện khác hợp lệ.

Log cần đúng user thực thi, time, event và rule/version. Không có log dưới người cấu hình không chứng minh job không gọi rule. Đọc giá trị cuối trên journal entry để xác nhận text và cost center, không chỉ nhìn thông báo thành công.

Đổi A99 về A01 trái chính sách không thay assignment nguồn và có thể chuyển sai trách nhiệm chi phí. Nếu A99 sai lựa chọn, validation trả lỗi là hành vi được yêu cầu. Default khi trống là đề bài khác, cần đánh giá điều kiện Coding Block/default chuẩn và giới hạn field.

Với ABTI, xác nhận event/interface của release; tài liệu đã nêu có event riêng và event Journal Entry Item thường không được sử dụng trong luồng đó. Kiểm tra logging, rule hỗ trợ và dữ liệu trước khi thay đổi. Không xóa một kiểm soát nghiệp vụ chỉ vì test sai event.

## 18. Tiêu chí hoàn tất

Một rule được thiết lập đủ cơ sở nghiệm thu khi đúng công cụ và edition/release; đúng context/event hoặc callup point; precondition cùng check/action đúng ý nghĩa; message và overwrite đúng quyết định; trạng thái runtime, phụ thuộc và đích triển khai được xác nhận.

Bằng chứng cuối cần cả điều hệ thống cho qua, điều bị chặn và giá trị sau suy dẫn, đồng thời đối chiếu được chứng từ FI, đối tượng CO và chứng từ nguồn liên quan. Nhờ đó, SAP Functional kiểm soát chất lượng dữ liệu mà vẫn giữ đúng phạm vi được sản phẩm hỗ trợ và tính nhất quán của quy trình nghiệp vụ.
