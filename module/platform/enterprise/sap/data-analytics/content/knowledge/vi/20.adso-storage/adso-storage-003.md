# Xác định cách lưu ảnh thay đổi từ nguồn

> **Trọng tâm bài học:** Chọn cách lưu ảnh nguồn, trạng thái hiện tại và đóng góp thay đổi bằng hợp đồng grain, mode, dấu và thứ tự có thể kiểm chứng. **Nguyên tắc cốt lõi:** Tách lần nhận khỏi sự kiện và khóa chứng từ, giữ thuộc tính cũ cho phần loại, rồi đối chiếu từng khóa trước khi dùng tổng tiền để kết luận đúng.

## Mục tiêu học tập

- Phân biệt after, before, additive, reverse và delete theo câu hỏi nghiệp vụ mà từng ảnh trả lời.
- Lập hợp đồng nguồn nêu rõ K, payload, thứ tự, danh tính sự kiện và phạm vi bằng chứng.
- Tính current state cùng đóng góp có dấu tại C0, C1 và C2, tách riêng VND với USD.
- Kiểm chứng replay, no-op, dòng zero, xóa và tái tạo mà không đánh đồng các loại số đếm.
- Phát hiện lỗi cùng tổng nhưng sai nhóm hoặc sai payload bằng đối chiếu độc lập.
- Viết hồ sơ bàn giao chỉ rõ cách lưu logic, tiêu chí nghiệm thu và các khả năng SAP còn chưa xác minh.

## 1. Một dòng vừa nhận chưa nói được phải lưu và tính thế nào

Một dòng chứng từ có số tiền 100.000, sau đó nguồn gửi 120.000. Nếu dòng sau là trạng thái mới, số tiền hiện tại là 120.000. Nếu dòng sau là khoản phát sinh thêm, kết quả lại là 220.000. Cùng hai con số nhưng khác hợp đồng ảnh thay đổi sẽ dẫn tới hai cách xử lý trái ngược nhau.

Trong chương **Lưu dữ liệu bằng aDSO** của module **SAP Data Analytics**, bài này giải quyết việc quyết định phải giữ những gì khi nguồn phát sinh thay đổi: ảnh nhận nguyên gốc, trạng thái hiện tại theo khóa, và thông tin thay đổi cần cho bước tiêu thụ tiếp theo. Chọn một aDSO có khả năng lưu dữ liệu chưa đủ; cần giải thích được các ảnh đó đại diện cho đối tượng gì và chúng đóng góp vào số liệu báo cáo như thế nào.

Đầu ra của bài là một hợp đồng ảnh nguồn và một bằng chứng đối chiếu trên fixture, không phải một đối tượng BW đã triển khai. Người học cần trả lời được: ảnh nào do nguồn gửi, ảnh nào do bước xử lý tạo ra; khóa nào nhận diện trạng thái, mã nào nhận diện sự kiện; số tiền đã có dấu hay chưa; và khi chỉ tiêu phân tích đổi nhóm thì giá trị cũ được loại khỏi nhóm cũ bằng cách nào.

**Ranh giới thực hành:** mọi source, client, mã chứng từ, sự kiện, điểm cắt và số tiền bên dưới đều tổng hợp. Mã JavaScript chỉ thao tác trong bộ nhớ. Không có kết nối SAP, RFC, subscription, tài khoản, tải DTP, activation thực, thay đổi cấu hình, truy cập bảng vật lý, deployment hoặc publication. Các nhãn SET/REMOVE và journal của lab không phải API hay bản tái hiện thuật toán activation SAP.

## 2. Phân biệt ảnh trạng thái, ảnh chênh lệch và lần nhận

### 2.1. Từ vựng tối thiểu

Trong bài, **ảnh trạng thái** trả lời “dòng này đang có giá trị nào”; **ảnh chênh lệch** trả lời “phần đóng góp cần cộng hoặc loại là bao nhiêu”. Một sự kiện thay đổi có thể tạo nhiều dòng đóng góp. Ngược lại, nhận nhiều lần cùng một sự kiện không nhất thiết có nhiều thay đổi nghiệp vụ.

SAP dùng record mode để phân biệt các dạng ảnh; mỗi delta process chỉ hỗ trợ một tập mode nhất định. Thứ tự dữ liệu đặc biệt quan trọng khi cập nhật overwrite: ảnh cũ đến sai thứ tự có thể thay ảnh mới. Vì vậy, phải xác minh cả dạng ảnh và serialization của DataSource, không chỉ ghi “delta supported”. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Bảng thuật ngữ dưới đây là định hướng đọc hồ sơ nguồn, không phải một bảng ánh xạ được phép áp cho mọi provider:

| Dạng ảnh | Câu hỏi nghiệp vụ | Ví dụ độc lập | Điều không được nhầm |
|---|---|---|---|
| After image | Trạng thái sau thay đổi là gì? | Cũ 100.000, mới 120.000 | 120.000 không mặc nhiên là phần tăng |
| Before image | Trạng thái trước thay đổi cần loại là gì? | Loại đóng góp cũ 100.000 | Không đồng nghĩa một giao dịch kinh doanh mới âm 100.000 |
| Additive image | Phần tăng/giảm cần áp dụng là gì? | Tăng 20.000 | Không được overwrite trạng thái 100.000 bằng 20.000 |
| Reverse image | Đóng góp cũ nào bị triệt tiêu? | Loại toàn bộ đóng góp của dòng bị hủy theo hợp đồng | Không tự tráo với delete chỉ có khóa |
| Delete image | Khóa nào không còn hiện hữu? | Xóa dòng K đã xác định | Amount bằng zero không đồng nghĩa không còn dòng |
| New image | Dòng mới nào xuất hiện? | Một K mới và payload ban đầu | “Nhận lần đầu” ở một consumer không tự chứng minh nghiệp vụ mới |

Các ký hiệu BW thường gặp gồm blank cho after image, X cho before image, D cho delete và R cho reverse. Giữ blank như một giá trị có nghĩa; không `trim` rồi đổi thành một mode mặc định khác. Nguồn hỗ trợ và phiên bản cụ thể vẫn quyết định cách dùng. [SAP Help — Delta Process, tài liệu nền tảng lịch sử](https://help.sap.com/saphelp_em900/helpdata/en/4f/18f6aa3fca410ae10000000a42189d/content.htm?no_cache=true)

### 2.2. Hai lớp dấu phải tách riêng

Giả sử chứng từ tín dụng có giá trị nghiệp vụ **-20.000 VND**. Để loại đóng góp của nó khỏi một tổng, phần triệt tiêu là **+20.000 VND**. Đây là đổi dấu đóng góp khi xử lý ảnh, không phải đổi chứng từ tín dụng thành chứng từ ghi nợ.

Phiếu mapping cần ghi hai điều độc lập:

1. Amount nguồn là số có dấu hay còn cần diễn giải trường debit/credit?
2. Payload của before/reverse đã mang dấu triệt tiêu hay bộ xử lý còn phải áp dấu theo mode?

Nếu không biết điều thứ hai, không được vừa đảo amount trong transformation vừa yêu cầu bước sau đảo thêm theo mode. Nếu không biết điều thứ nhất, không được dùng trị tuyệt đối để “làm sạch” số âm. Hai cách sai có thể bù nhau trên một dòng và vẫn hỏng khi gặp loại chứng từ khác.

Trong fixture của bài, amount của trạng thái đã có dấu nghiệp vụ. Hàm tạo đóng góp áp dấu -1 hoặc +1 đúng một lần. Quy ước này do bài đặt ra; không suy rằng payload của một extractor SAP bất kỳ cũng có cùng biểu diễn.

### 2.3. Không dùng số dòng làm một đại lượng duy nhất

| Đại lượng | Đơn vị đếm | Có tăng khi phát lại cùng sự kiện? |
|---|---|---|
| Lần nhận | Một delivery được ghi nhận | Có, trong journal lab |
| Sự kiện duy nhất được áp dụng | Một event ID cùng payload đã xác minh | Không |
| Khóa từng xuất hiện | Một khóa nghiệp vụ trong phạm vi lịch sử đang xét | Không, trừ khóa mới |
| Dòng hiện tại | Một khóa còn hiện hữu tại điểm cắt | Không |
| Dòng đóng góp | Một phần cộng hoặc loại cho báo cáo | Không với replay bị nhận diện |

Kết luận “tải được 14 dòng nên có 14 chứng từ” không có nghĩa khi 14 là số delivery, trong đó có bản nhận lại và có ảnh sửa/xóa.

## 3. Lập hợp đồng ảnh trước khi chọn cách lưu

### 3.1. Danh tính và phạm vi áp dụng

Phiếu hợp đồng cần đủ thông tin để người khác biết hai lần đọc có đang nói về cùng một nguồn hay không. Một tên kiểu “Finance delta” không đủ phân biệt client, provider, phiên bản và phạm vi chứng từ.

| Nhóm | Nội dung cần chốt trong hồ sơ | Lý do cần trước khi lưu ảnh |
|---|---|---|
| Nguồn | Namespace nguồn, client/tenant, provider, release hoặc revision bằng chứng | Tránh ghép ảnh từ hai nguồn có mã chứng từ trùng |
| Grain | Một dòng là gì; toàn bộ khóa nghiệp vụ | Phân biệt sửa cùng dòng với hai dòng khác nhau |
| Mode | Tập dạng ảnh có thể phát; ý nghĩa blank/null/unknown | Không tự tạo semantics cho mode lạ |
| Payload | Trường bắt buộc của từng mode, kiểu, đơn vị, dấu | Delete có thể không có amount; SET phải đủ trạng thái theo hợp đồng |
| Thứ tự | Thứ tự nào được bảo đảm, tại phạm vi nào | Không lấy giờ nhận thay thứ tự thay đổi |
| Danh tính sự kiện | Có hay không một ID ổn định và cách xác định replay | Không dedup chỉ bằng amount hoặc khóa trạng thái |
| Đường cơ sở | Snapshot/baseline nào được công nhận, cùng scope nào | Delta không tự cho biết trạng thái ban đầu |
| Xóa | Phân biệt xóa vật lý, cờ hủy, reverse và hết scope | Không biến một dòng vắng do filter thành lệnh xóa |
| Thay đổi khóa | Có được sửa thành phần khóa không; nếu có thể hiện thế nào | Không bỏ lại khóa cũ khi tạo khóa mới |
| Tiêu thụ tiếp | Consumer cần current state hay đóng góp thay đổi | Không đưa after image vào một tổng cộng dồn |

Đây là cấu trúc hồ sơ do bài đề xuất, không phải danh sách cột chuẩn phải thêm vào DataSource. Nếu một nguồn không cung cấp event ID hay version, ghi rõ thiếu và thiết kế bằng chứng phù hợp; không chế tạo ID từ thời gian hiện tại rồi gọi đó là bảo đảm exactly-once của nguồn.

### 3.2. Giữ ảnh nguyên gốc và envelope tách khỏi diễn giải

Một ảnh được nhận nên được hiểu cùng ngữ cảnh vận chuyển của nó. Trong một thiết kế có vùng bằng chứng được phê duyệt, có thể tách:

- **Payload nguồn:** khóa và các giá trị nguồn thực gửi, kể cả blank/null có nghĩa.
- **Envelope:** nguồn, phạm vi, mã lần nhận, mã batch/request nếu thực có, vị trí trong batch và liên kết đến bằng chứng nguồn.
- **Diễn giải:** mode đã chuẩn hóa, quy tắc mapping, quyết định áp dụng/giữ lại và phiên bản quy tắc.

Không thay raw amount bằng amount sau quy đổi rồi vẫn gọi là bản nguồn nguyên vẹn. Không dùng số request làm khóa chứng từ. Không bịa technical ID giống mã SAP để lấp chỗ chưa thu thập được.

Ví dụ envelope **thuần lab**:

```text
receipt = LAB-DELIVERY-14
provider = SYNTHETIC_STATE_SOURCE/v1
scope = SIM_A và SIM_B, client100, năm2026, ledger0L
sourceEventId = e6
sourceVersion = 2 tại K của e6
rawMode = SET theo hợp đồng lab, không phải 0RECORDMODE
normalizedDecision = DUPLICATE, không áp dụng lại
rule = IMAGE-LAB-v1
```

Hai receipt có thể cùng sourceEventId. Điều đó không làm receipt trùng; nó cho biết cùng một thay đổi đã được giao nhiều lần. Ngược lại, hai sourceEventId khác nhau không tự bảo đảm hai ảnh đều hợp lệ nếu chúng mâu thuẫn cùng version.

### 3.3. Chưa biết mode phải giữ là chưa biết

Một dòng thiếu mode không được tự coi là after image chỉ vì đa số dòng khác là after image. Một file FULL không có dòng K không được tự coi là delete nếu chưa chứng minh file đầy đủ, cùng scope và cùng điểm cắt. Một timestamp tăng không chứng minh nguồn phát được xóa.

Trong hồ sơ, dùng kết luận có điều kiện: “chưa đủ bằng chứng diễn giải ảnh” và nêu trường hoặc tài liệu còn thiếu. Không xử lý bằng cách xóa mode lỗi, lấy trị tuyệt đối của amount hoặc chọn bản có thời gian nhận lớn nhất.

## 4. Ảnh nguồn khác với trạng thái và change log của aDSO

### 4.1. Ba vai trò lưu trữ

Trong Standard aDSO có **Write Change Log**, dữ liệu được nhận vào inbound; activation cập nhật active data và ghi thay đổi vào change log. Active data mang trạng thái hiện tại theo semantic key; change log phục vụ delta sang đích tiếp theo. Khả năng cập nhật key figure có các lựa chọn như overwrite, add hoặc not update. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Không suy ra ba điều sau từ mô tả đó:

1. Mọi cấu hình aDSO đều có cùng ba vùng với cùng vòng đời.
2. Inbound là kho lưu bất biến vĩnh viễn cho mọi ảnh đã đến.
3. Change log là bản sao byte-for-byte của payload nguồn.

Ví dụ bài học cập nhật của SAP cho thấy change log có thể ghi ảnh trước và sau trong quá trình activation khi một giá trị cùng semantic key được thay thế. Vì vậy, có một before image ở change log không chứng minh chính nguồn đã gửi before image. [SAP Learning — Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

| Artifact trong phân tích | Chứng minh được điều gì khi có đủ bằng chứng? | Không tự chứng minh |
|---|---|---|
| Ảnh nguồn và envelope | Nguồn thực giao payload nào trong phạm vi ghi nhận | Trạng thái active đã cập nhật đúng |
| Trạng thái hiện tại | K còn tồn tại với payload nào tại cut đang xét | Toàn bộ lần nhận hoặc mọi trạng thái quá khứ |
| Thay đổi phát ra | Phần đóng góp giữa hai trạng thái đã được biểu diễn thế nào | Nguồn đã trực tiếp phát đúng các dòng này |
| Bản đối chiếu nguồn độc lập | Trạng thái đích có khớp kỳ vọng cùng cut/scope không | Quyền vận hành, hiệu năng hoặc khả năng phục hồi thực |

Tên bảng hay view vật lý không phải hợp đồng tích hợp. Bài này không hướng dẫn đọc/ghi trực tiếp bảng nội bộ để tự thay cơ chế activation hoặc delta.

### 4.2. Không gán cùng một phép toán cho mọi đích

Định hướng của SAP là phải khớp dạng ảnh với cách cập nhật: after image phù hợp với overwrite trong mô hình hỗ trợ activation; additive cần phép cộng; một luồng cộng dồn cần thông tin loại đóng góp cũ khi trạng thái thay đổi. Không được đưa after image trực tiếp vào tổng rồi hy vọng semantic key tự sửa phép cộng. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Với một hồ sơ có thật, cần kiểm tra tổ hợp cấu hình, release và transformation thực tế trước khi chốt. Bảng sau là câu hỏi thiết kế của bài, không thay thế ma trận hỗ trợ sản phẩm:

| Consumer cần | Bằng chứng tối thiểu phải có | Nếu thiếu |
|---|---|---|
| Current state từ after image | Khóa đầy đủ, thứ tự đáng tin và quy tắc thay thế/xóa | Giữ lại, không mặc định append hoặc last-arrival-wins |
| Tổng từ additive | Định nghĩa phần tăng/giảm, đơn vị và quản lý replay | Chưa thể cộng an toàn |
| Tổng từ cặp before/after | Đủ hai vế và thuộc tính nhóm cũ/mới | Không tự tạo before từ một số tổng |
| Tổng từ current state đã chuẩn hóa | Đường so sánh old/new đáng tin và bằng chứng phát thay đổi | Không gọi tổng chênh hai grand total là delta đầy đủ |
| Lịch sử nhận ảnh | Raw/envelope, quyền và vòng đời được phê duyệt | Không coi inbound mặc nhiên đáp ứng yêu cầu lưu chứng cứ |

### 4.3. Mapping mode không phải thao tác đổi tên cột

Đối với một số luồng ODP, SAP mô tả việc tính 0RECORDMODE từ ODQ_CHANGEMODE và ODQ_ENTITYCNTR trong transformation. Điều đó cho thấy chỉ giữ một cột có tên gần giống “operation” chưa đủ để chứng minh mode BW đúng; phải có mapping áp dụng đúng provider. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

Lab cố ý dùng SET và REMOVE thay vì giả làm ROCANCEL hay ODQ fields. Không chuyển trực tiếp hai nhãn lab này vào SAP. Bằng chứng diễn giải mode sản phẩm và bằng chứng phép tính trên dữ liệu tổng hợp là hai thứ riêng biệt.

### 4.4. Đường bằng chứng từ ảnh đến báo cáo

```mermaid
flowchart TD
  A["Ảnh nguồn và envelope giả lập"] --> B["Kiểm schema, K, mode, đơn vị"]
  B --> C{"Hợp đồng đủ và hợp lệ?"}
  C -->|Không| H["Từ chối batch; đầu vào không đổi"]
  C -->|Có| D{"Event ID đã có?"}
  D -->|Cùng payload| R["Thêm receipt DUPLICATE; không áp lại"]
  D -->|Khác payload| H
  D -->|Chưa có| E["Kiểm version và old state"]
  E -->|Không hợp lệ| H
  E -->|Hợp lệ| F["Tạo current mới và ledger old/new"]
  F --> G["So snapshot độc lập từng K và payload"]
  R --> G
  G --> I["So nhóm count/amount và C0 cộng ledger"]
  I --> J["Hồ sơ PASS lab; SAP thật chưa xác minh"]
```

Sơ đồ mô tả hàm và hồ sơ của IMAGE-LAB-v1, không phải sơ đồ xử lý nội bộ BW. Nhánh receipt không quay lại phép cộng. Nhánh lỗi xảy ra trên bản sao batch; muốn nói một request SAP có cùng tính chất phải có bằng chứng runtime riêng. Việc hai kết quả cùng đến hồ sơ cuối không có nghĩa chúng là cùng artifact để cộng amount.

## 5. Khi cùng một tổng vẫn che giấu ảnh sai

### 5.1. Đổi nhóm nhưng không đổi tiền

Giả sử một dòng 50.000 VND chuyển từ STORE sang ONLINE. Grand total không đổi, nhưng báo cáo theo channel phải giảm STORE 50.000 và tăng ONLINE 50.000. Một additive amount bằng zero, nếu không có thông tin đổi nhóm, không diễn đạt đủ thay đổi này.

Đây là lý do ảnh trước phải giữ thuộc tính nhóm **cũ**, không chỉ amount cũ. Nếu lấy channel mới ghép vào before, cặp -50.000 và +50.000 sẽ triệt tiêu ngay trong ONLINE, để lại STORE sai 50.000.

### 5.2. Zero khác với delete

Một dòng zero có thể vẫn là một chứng từ hợp lệ và vẫn góp vào số dòng, tập khóa, tỷ lệ hoặc điều kiện nghiệp vụ. Xóa dòng zero không làm grand total đổi. Bài kiểm chỉ SUM vì vậy không phát hiện được mất khóa.

Delete chỉ có khóa và reverse có amount cũng không được coi là một biểu diễn duy nhất. Với delete, muốn tạo đóng góp loại khỏi tổng có thể cần trạng thái trước đã được xác minh. Với reverse, phải hiểu amount và dấu theo hợp đồng nhận được. Không tự điền amount=0 khi delete thiếu amount rồi đánh dấu đã giải quyết.

### 5.3. Bỏ khóa cũ không đồng nghĩa sửa khóa

Nếu company, ledger hoặc item đổi, hồ sơ phải nói đây là hai hành động trên hai K hay có một semantics đổi khóa riêng. Chỉ ghi after image tại K mới có thể để K cũ còn trong active state. Không dedup bằng document để ép hai K thành một.

Trong lab, bảy thành phần K là bất biến. Một event chỉ SET hoặc REMOVE tại một K. Tình huống đổi khóa thật nằm ngoài oracle và phải bổ sung hợp đồng trước khi diễn giải.

## 6. Fixture IMAGE-LAB-v1

### 6.1. Quy ước và khóa

Một dòng là trạng thái của một dòng chứng từ tại nguồn, client, company, năm tài chính và ledger xác định. Khóa:

```text
K = [source, client, company, fiscalYear, ledger, document, item]
```

Tất cả thành phần là chuỗi; giữ nguyên số không đầu. Currency và channel là data fields trong **hợp đồng lab này**, không phải thành phần K. Hai currency không được cộng lẫn. Amount là số nguyên có dấu theo đơn vị nhỏ nhất do fixture quy định: VND dùng đồng, USD dùng cent. Không suy scale của một field SAP thực từ quy ước này.

| ref | source | client | company | fiscalYear | ledger | document | item |
|---|---|---|---|---|---|---|---|
| k1 | SIM_A | 100 | 1000 | 2026 | 0L | 9001 | 001 |
| k2 | SIM_A | 100 | 1000 | 2026 | 0L | 9001 | 002 |
| k3 | SIM_A | 100 | 1000 | 2026 | 0L | 9002 | 001 |
| k4 | SIM_A | 100 | 2000 | 2026 | 0L | 9001 | 001 |
| k5 | SIM_A | 100 | 1000 | 2026 | 0L | 9003 | 001 |
| k6 | SIM_B | 100 | 1000 | 2026 | 0L | 9001 | 001 |
| k7 | SIM_A | 100 | 1000 | 2026 | 0L | 9004 | 001 |
| k8 | SIM_A | 100 | 1000 | 2026 | 0L | 9005 | 001 |

k1, k4 và k6 cố ý trùng document/item. Company hoặc source khác làm chúng là ba dòng hợp lệ, không phải ba bản phát lại.

### 6.2. Đường cơ sở C0

Snapshot C0 được **giả định đầy đủ** đúng scope của lab. Không có kết nối để chứng minh điều này trên nguồn thật. Mọi dòng ở C0 có version=1.

| ref | currency | channel | amountMinor |
|---|---|---|---:|
| k1 | VND | ONLINE | 100000 |
| k2 | VND | ONLINE | -20000 |
| k3 | VND | STORE | 50000 |
| k4 | VND | ONLINE | 80000 |
| k5 | USD | STORE | 12500 |
| k6 | VND | ONLINE | 30000 |

C0 có sáu K. VND = 100000 - 20000 + 50000 + 80000 + 30000 = **240000**; USD = **12500 cent**, tức 125,00 USD. Không có “tổng 252500” mang ý nghĩa tiền tệ.

### 6.3. Các thay đổi nguồn

SET luôn mang toàn bộ payload trạng thái theo schema lab. REMOVE chỉ có khóa và version, payload=null. Version tăng liên tiếp trên từng K, kể cả khi K đang vắng sau xóa; đây là bảo đảm giả định riêng của fixture, không phải thuộc tính mặc định của SAP.

| Event | K | Mode | Version | currency | channel | amountMinor |
|---|---|---|---:|---|---|---:|
| e1 | k1 | SET | 2 | VND | ONLINE | 120000 |
| e2 | k2 | SET | 2 | VND | ONLINE | -15000 |
| e3 | k3 | SET | 2 | VND | ONLINE | 50000 |
| e4 | k4 | REMOVE | 2 | — | — | — |
| e5 | k7 | SET | 1 | VND | STORE | 0 |
| e6 | k5 | SET | 2 | USD | STORE | 10000 |
| e7 | k1 | SET | 3 | VND | ONLINE | 110000 |
| e8 | k8 | SET | 1 | VND | STORE | 25000 |
| e9 | k8 | REMOVE | 2 | — | — | — |
| e10 | k8 | SET | 3 | VND | STORE | 30000 |
| e11 | k6 | SET | 2 | VND | ONLINE | 30000 |
| e12 | k3 | REMOVE | 3 | — | — | — |

- **C1:** sau e1–e6.
- **C2:** sau e7–e12 tiếp nối C1.
- Sau C2, nhận lại e1 và e6 với nội dung logic như cũ. Hai lần này là replay, không phải sửa mới.

e11 là event mới có version mới dù amount và channel không đổi. Không dedup e11 bằng payload trạng thái giống C0. e10 tái tạo k8 sau xóa; giữ version xóa giúp nhận ra ảnh cũ không được làm k8 sống lại sai thời điểm.

### 6.4. Quy tắc xử lý được chọn cho lab

1. Xác thực schema và miền giá trị trước khi diễn giải.
2. Event ID đã gặp với cùng nội dung chuẩn hóa: thêm một receipt DUPLICATE nhưng không áp lại.
3. Cùng event ID khác nội dung: từ chối EVENT_CONFLICT.
4. Event mới phải có version kế tiếp của K; nếu không, từ chối VERSION_SEQUENCE.
5. REMOVE yêu cầu K đang tồn tại; xóa lại bằng ID mới không được mặc nhiên coi là replay.
6. Khi thay một trạng thái cũ bằng trạng thái mới: tạo đóng góp loại old và thêm new, giữ thuộc tính của từng phía.
7. Khi xóa: tạo đóng góp loại old. Khi tạo mới: chỉ thêm new.
8. Giữ zero row và đóng góp zero kèm biến động số dòng; không xóa vì amount=0.
9. Các bước của một batch lab chạy trên bản sao; lỗi làm batch đó không thay đổi đầu vào.

Quy tắc thứ chín chỉ là tính chất hàm trong bộ nhớ. Nó không tuyên bố DTP/activation SAP thực có cùng transaction boundary, thứ tự lỗi hoặc mã lỗi.

## 7. Tự tính ảnh đầu ra trước khi chạy oracle

### 7.1. Dòng đóng góp không phải ảnh nguồn mới

Ledger lab được tính từ old/new đã chấp nhận. `rowDelta=-1` loại một dòng khỏi nhóm cũ; `rowDelta=+1` thêm một dòng vào nhóm mới. AmountDelta có dấu đóng góp đã áp dụng. Không đảo dấu lần nữa khi cộng ledger.

| Event | Đóng góp loại old | Đóng góp thêm new | Số dòng ledger |
|---|---|---|---:|
| e1 | ONLINE VND -100000 | ONLINE VND +120000 | 2 |
| e2 | ONLINE VND +20000 | ONLINE VND -15000 | 2 |
| e3 | STORE VND -50000 | ONLINE VND +50000 | 2 |
| e4 | company2000/ONLINE VND -80000 | Không có | 1 |
| e5 | Không có | STORE VND 0, rowDelta=+1 | 1 |
| e6 | STORE USD -12500 | STORE USD +10000 | 2 |
| e7 | ONLINE VND -120000 | ONLINE VND +110000 | 2 |
| e8 | Không có | STORE VND +25000 | 1 |
| e9 | STORE VND -25000 | Không có | 1 |
| e10 | Không có | STORE VND +30000 | 1 |
| e11 | ONLINE VND -30000 | ONLINE VND +30000 | 2 |
| e12 | ONLINE VND -50000 | Không có | 1 |

Có **18 dòng đóng góp** cho 12 event duy nhất. Mô hình lab cố ý giữ cả hai vế của e11 để dễ truy vết, dù net bằng zero. Không dùng con số 18 để dự báo số dòng change log thực: runtime SAP có thể có cách xử lý/gộp khác tùy tổ hợp đã xác minh.

### 7.2. Các mốc số liệu độc lập

| Điểm cắt | Dòng hiện hữu | Tổng VND, đồng | Tổng USD, cent |
|---|---:|---:|---:|
| C0 | 6 | 240000 | 12500 |
| C1 | 6 | 185000 | 10000 |
| C2 | 6 | 155000 | 10000 |
| C2 sau hai replay | 6 | 155000 | 10000 |

Diễn giải VND C1: tăng 20000 ở e1, tăng 5000 ở e2 vì số âm bớt âm, e3 không đổi grand total, e4 giảm 80000, e5 thêm zero. Kết quả 240000 + 20000 + 5000 - 80000 = 185000.

Diễn giải VND C2: e7 giảm 10000; e8 tăng 25000; e9 giảm 25000; e10 tăng 30000; e11 không đổi tiền; e12 giảm 50000. Net giai đoạn hai là -30000, còn 155000.

USD giảm 2500 cent tại e6 rồi không đổi. Mọi số liệu là current-state của fixture, không phải doanh thu được chứng nhận hoặc chỉ tiêu được phép cộng trên mọi chiều thời gian.

### 7.3. Snapshot C2 dùng làm đáp án độc lập

| ref | Version hiện hành hoặc tombstone | Trạng thái | currency | channel | amountMinor |
|---|---:|---|---|---|---:|
| k1 | 3 | Tồn tại | VND | ONLINE | 110000 |
| k2 | 2 | Tồn tại | VND | ONLINE | -15000 |
| k3 | 3 | Đã xóa | — | — | — |
| k4 | 2 | Đã xóa | — | — | — |
| k5 | 2 | Tồn tại | USD | STORE | 10000 |
| k6 | 2 | Tồn tại | VND | ONLINE | 30000 |
| k7 | 1 | Tồn tại, kể cả zero | VND | STORE | 0 |
| k8 | 3 | Tái tạo sau xóa | VND | STORE | 30000 |

Có tám K từng xuất hiện, nhưng chỉ sáu K đang tồn tại. C2 VND có năm dòng, USD có một dòng. Các nhóm C2 theo company/currency/channel:

| company | currency | channel | Số dòng | amountMinor |
|---|---|---|---:|---:|
| 1000 | VND | ONLINE | 3 | 125000 |
| 1000 | VND | STORE | 2 | 30000 |
| 1000 | USD | STORE | 1 | 10000 |

Nhóm company2000 không còn dòng. Một bucket có count=0 và amount=0 sau cộng baseline với ledger không phải một chứng từ zero; còn k7 là một dòng zero thực sự, count=1 tại K đó.

## 8. Oracle JavaScript chỉ chạy trong bộ nhớ

### 8.1. Phạm vi kiểm chứng

Đoạn mã không dùng thư viện, file, mạng hoặc SAP. Có thể đọc và tự tính kết quả mà không chạy. Nếu chạy trong một JavaScript runtime hỗ trợ `structuredClone`, mã chỉ tạo Map/Array và in một kết quả PASS hoặc ném lỗi.

Kỳ vọng C2 được viết bằng literal gồm **toàn bộ khóa**, version và payload, không lấy từ reducer cần kiểm. Ngoài đối chiếu từng dòng, oracle so ledger với snapshot theo nhóm, thử lỗi cùng tổng nhưng sai khóa/payload và kiểm batch lỗi không thay đầu vào.

```javascript
"use strict";
let checks = 0;
const ok = (v, label) => { checks++; if (!v) throw Error(label); };
const fail = code => { throw Error(code); };
const plain = o => o !== null && typeof o === "object" &&
  Object.getPrototypeOf(o) === Object.prototype;
const shape = (o, names) => plain(o) &&
  JSON.stringify(Object.keys(o).sort()) === JSON.stringify([...names].sort());
const keyOf = key => JSON.stringify(key);
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const K = {
  k1:["SIM_A","100","1000","2026","0L","9001","001"],
  k2:["SIM_A","100","1000","2026","0L","9001","002"],
  k3:["SIM_A","100","1000","2026","0L","9002","001"],
  k4:["SIM_A","100","2000","2026","0L","9001","001"],
  k5:["SIM_A","100","1000","2026","0L","9003","001"],
  k6:["SIM_B","100","1000","2026","0L","9001","001"],
  k7:["SIM_A","100","1000","2026","0L","9004","001"],
  k8:["SIM_A","100","1000","2026","0L","9005","001"]
};
const p = (amount,currency,channel) => ({amount,currency,channel});
const event = (id,ref,version,mode,payload) =>
  ({id,key:[...K[ref]],version,mode,payload});
const source = [
  event("e1","k1",2,"SET",p(120000,"VND","ONLINE")),
  event("e2","k2",2,"SET",p(-15000,"VND","ONLINE")),
  event("e3","k3",2,"SET",p(50000,"VND","ONLINE")),
  event("e4","k4",2,"REMOVE",null),
  event("e5","k7",1,"SET",p(0,"VND","STORE")),
  event("e6","k5",2,"SET",p(10000,"USD","STORE")),
  event("e7","k1",3,"SET",p(110000,"VND","ONLINE")),
  event("e8","k8",1,"SET",p(25000,"VND","STORE")),
  event("e9","k8",2,"REMOVE",null),
  event("e10","k8",3,"SET",p(30000,"VND","STORE")),
  event("e11","k6",2,"SET",p(30000,"VND","ONLINE")),
  event("e12","k3",3,"REMOVE",null)
];
const baseline = [
  ["k1",100000,"VND","ONLINE"], ["k2",-20000,"VND","ONLINE"],
  ["k3",50000,"VND","STORE"], ["k4",80000,"VND","ONLINE"],
  ["k5",12500,"USD","STORE"], ["k6",30000,"VND","ONLINE"]
].map(([ref,amount,currency,channel]) =>
  ({key:[...K[ref]],version:1,payload:p(amount,currency,channel)}));

function validate(e) {
  if (!shape(e,["id","key","version","mode","payload"])) fail("EVENT_SHAPE");
  if (typeof e.id !== "string" || !/^[a-zA-Z0-9_-]+$/.test(e.id)) fail("EVENT_ID");
  if (!Array.isArray(e.key) || e.key.length !== 7 ||
      ![0,1,2,3,4,5,6].every(i => Object.prototype.hasOwnProperty.call(e.key,i) &&
        typeof e.key[i] === "string" && e.key[i].length > 0 && e.key[i].trim() === e.key[i]))
    fail("KEY");
  if (!Number.isSafeInteger(e.version) || e.version < 1) fail("VERSION_FIELD");
  if (e.mode !== "SET" && e.mode !== "REMOVE") fail("MODE");
  if (e.mode === "REMOVE") {
    if (e.payload !== null) fail("PAYLOAD_SHAPE");
    return;
  }
  if (!shape(e.payload,["amount","currency","channel"])) fail("PAYLOAD_SHAPE");
  if (!Number.isSafeInteger(e.payload.amount) || Object.is(e.payload.amount,-0))
    fail("PAYLOAD_AMOUNT");
  if (typeof e.payload.currency !== "string" ||
      !["VND","USD"].includes(e.payload.currency)) fail("PAYLOAD_CURRENCY");
  if (typeof e.payload.channel !== "string" ||
      !["ONLINE","STORE"].includes(e.payload.channel)) fail("PAYLOAD_CHANNEL");
}
function canonical(e) {
  return JSON.stringify([e.id,e.key,e.version,e.mode,e.payload === null ? null :
    [e.payload.amount,e.payload.currency,e.payload.channel]]);
}
function seed(rows) {
  const s = {rows:new Map(),versions:new Map(),seen:new Map(),
    receipts:[],ledger:[],applied:0};
  for (const r of rows) {
    validate({id:"seed",key:r.key,version:r.version,mode:"SET",payload:r.payload});
    const k=keyOf(r.key);
    if (s.rows.has(k)) fail("BASELINE_DUPLICATE");
    s.rows.set(k,structuredClone(r)); s.versions.set(k,r.version);
  }
  return s;
}
function contribution(r, sign, id) {
  return {id,key:[...r.key],sourceVersion:r.version,
    currency:r.payload.currency,channel:r.payload.channel,
    rowDelta:sign,amountDelta:sign*r.payload.amount};
}
function applyOne(s,e) {
  validate(e);
  const sig=canonical(e), k=keyOf(e.key);
  if (s.seen.has(e.id)) {
    if (s.seen.get(e.id) !== sig) fail("EVENT_CONFLICT");
    s.receipts.push({id:e.id,decision:"DUPLICATE",raw:structuredClone(e)});
    return;
  }
  if (e.version !== (s.versions.get(k) ?? 0)+1) fail("VERSION_SEQUENCE");
  const old=s.rows.get(k);
  if (e.mode === "REMOVE" && !old) fail("MISSING_ROW");
  // All validation precedes mutation. This is a lab rule, not SAP activation code.
  if (old) s.ledger.push(contribution(old,-1,e.id));
  if (e.mode === "SET") {
    const next={key:[...e.key],version:e.version,payload:structuredClone(e.payload)};
    s.rows.set(k,next); s.ledger.push(contribution(next,+1,e.id));
  } else s.rows.delete(k);
  s.versions.set(k,e.version); s.seen.set(e.id,sig); s.applied++;
  s.receipts.push({id:e.id,decision:"APPLIED",raw:structuredClone(e)});
}
function applyBatch(original,events) {
  const candidate=structuredClone(original);
  for (const e of events) applyOne(candidate,e);
  return candidate;
}
function stateSignature(s) {
  return [...s.rows.values()].map(r => [...r.key,r.version,r.payload.currency,
    r.payload.channel,r.payload.amount]).sort((a,b)=>keyOf(a).localeCompare(keyOf(b)));
}
function fingerprint(s) {
  return JSON.stringify({rows:stateSignature(s),versions:[...s.versions].sort(),
    seen:[...s.seen].sort(),receipts:s.receipts,ledger:s.ledger,applied:s.applied});
}
function bucket(contributions) {
  const b=new Map();
  for (const r of contributions) {
    const g=JSON.stringify([r.key[2],r.currency,r.channel]);
    const v=b.get(g) ?? {count:0,amount:0n};
    v.count += r.rowDelta; v.amount += BigInt(r.amountDelta); b.set(g,v);
  }
  return [...b].filter(([,v])=>v.count!==0 || v.amount!==0n)
    .map(([g,v])=>[...JSON.parse(g),v.count,v.amount.toString()])
    .sort((a,b)=>keyOf(a).localeCompare(keyOf(b)));
}
const currentContrib = s => [...s.rows.values()].map(r=>contribution(r,+1,"state"));
function currencyTotals(s) {
  const sums={VND:0n,USD:0n};
  for (const r of s.rows.values()) sums[r.payload.currency]+=BigInt(r.payload.amount);
  return [s.rows.size,sums.VND.toString(),sums.USD.toString()];
}
function mustFail(s,events,code,label) {
  const before=fingerprint(s); let actual="NO_ERROR";
  try { applyBatch(s,events); } catch (e) { actual=e.message; }
  ok(actual===code,label+": "+actual);
  ok(fingerprint(s)===before,label+": input mutated");
}

const inputBefore=JSON.stringify({baseline,source});
const c0=seed(baseline);
const c1=applyBatch(c0,source.slice(0,6));
const c2=applyBatch(c1,[...source.slice(6),source[0],source[5]]);
ok(same(currencyTotals(c0),[6,"240000","12500"]),"C0 totals");
ok(same(currencyTotals(c1),[6,"185000","10000"]),"C1 totals");
ok(same(currencyTotals(c2),[6,"155000","10000"]),"C2 totals");
ok(c2.applied===12 && c2.seen.size===12,"unique events");
ok(c2.receipts.length===14 && c2.receipts.filter(x=>x.decision==="DUPLICATE").length===2,
  "deliveries and replay");
ok(c2.versions.size===8 && c2.rows.size===6,"ever versus current keys");
ok(c2.ledger.length===18,"derived contributions");
const refOf = new Map(Object.entries(K).map(([ref,key])=>[keyOf(key),ref]));
const expectedLedger = [
 ["e1","k1",1,"VND","ONLINE",-1,-100000],
 ["e1","k1",2,"VND","ONLINE",1,120000],
 ["e2","k2",1,"VND","ONLINE",-1,20000],
 ["e2","k2",2,"VND","ONLINE",1,-15000],
 ["e3","k3",1,"VND","STORE",-1,-50000],
 ["e3","k3",2,"VND","ONLINE",1,50000],
 ["e4","k4",1,"VND","ONLINE",-1,-80000],
 ["e5","k7",1,"VND","STORE",1,0],
 ["e6","k5",1,"USD","STORE",-1,-12500],
 ["e6","k5",2,"USD","STORE",1,10000],
 ["e7","k1",2,"VND","ONLINE",-1,-120000],
 ["e7","k1",3,"VND","ONLINE",1,110000],
 ["e8","k8",1,"VND","STORE",1,25000],
 ["e9","k8",1,"VND","STORE",-1,-25000],
 ["e10","k8",3,"VND","STORE",1,30000],
 ["e11","k6",1,"VND","ONLINE",-1,-30000],
 ["e11","k6",2,"VND","ONLINE",1,30000],
 ["e12","k3",2,"VND","ONLINE",-1,-50000]
];
ok(same(c2.ledger.map(r=>[r.id,refOf.get(keyOf(r.key)),r.sourceVersion,
  r.currency,r.channel,r.rowDelta,r.amountDelta]),expectedLedger),
  "independent per-contribution identity, version, group, sign and amount");
ok(c2.rows.has(keyOf(K.k7)) && c2.rows.get(keyOf(K.k7)).payload.amount===0,"zero survives");
ok(!c2.rows.has(keyOf(K.k3)) && c2.versions.get(keyOf(K.k3))===3,"k3 tombstone");
ok(!c2.rows.has(keyOf(K.k4)) && c2.versions.get(keyOf(K.k4))===2,"k4 tombstone");

// Independent expected full keys, versions and payloads, not generated by reducer.
const expectedC2 = [
 ["SIM_A","100","1000","2026","0L","9001","001",3,"VND","ONLINE",110000],
 ["SIM_A","100","1000","2026","0L","9001","002",2,"VND","ONLINE",-15000],
 ["SIM_A","100","1000","2026","0L","9003","001",2,"USD","STORE",10000],
 ["SIM_B","100","1000","2026","0L","9001","001",2,"VND","ONLINE",30000],
 ["SIM_A","100","1000","2026","0L","9004","001",1,"VND","STORE",0],
 ["SIM_A","100","1000","2026","0L","9005","001",3,"VND","STORE",30000]
].sort((a,b)=>keyOf(a).localeCompare(keyOf(b)));
ok(same(stateSignature(c2),expectedC2),"independent C2 full-row snapshot");
const expectedGroups = [
 ["1000","USD","STORE",1,"10000"],
 ["1000","VND","ONLINE",3,"125000"],
 ["1000","VND","STORE",2,"30000"]
].sort((a,b)=>keyOf(a).localeCompare(keyOf(b)));
ok(same(bucket(currentContrib(c2)),expectedGroups),"independent C2 groups");
ok(same(bucket([...currentContrib(c0),...c2.ledger]),expectedGroups),
  "baseline plus derived ledger equals C2 groups");
ok(same(bucket(currentContrib(c1)),[
 ["1000","USD","STORE",1,"10000"],
 ["1000","VND","ONLINE",4,"185000"],
 ["1000","VND","STORE",1,"0"]
].sort((a,b)=>keyOf(a).localeCompare(keyOf(b)))),"C1 dimensional movement");
ok(c2.receipts.at(-2).id==="e1" && c2.receipts.at(-2).decision==="DUPLICATE",
  "old event replay is duplicate before version check");
ok(c2.seen.has("e11"),"unchanged payload with new version is still an event");

const offset=structuredClone(c2);
offset.rows.get(keyOf(K.k1)).payload.amount-=10000;
offset.rows.get(keyOf(K.k2)).payload.amount+=10000;
ok(same(currencyTotals(offset),currencyTotals(c2)),"offset preserves grand totals");
ok(same(bucket(currentContrib(offset)),expectedGroups),"offset preserves groups");
ok(!same(stateSignature(offset),expectedC2),"full-row check catches offset");
const missingZero=structuredClone(c2); missingZero.rows.delete(keyOf(K.k7));
ok(currencyTotals(missingZero)[1]===currencyTotals(c2)[1],"zero loss preserves VND sum");
ok(!same(stateSignature(missingZero),expectedC2),"full-row check catches zero loss");
const wrongChannel=structuredClone(c1);
wrongChannel.rows.get(keyOf(K.k3)).payload.channel="STORE";
ok(same(currencyTotals(wrongChannel),currencyTotals(c1)),"wrong group preserves totals");
ok(!same(bucket(currentContrib(wrongChannel)),bucket(currentContrib(c1))),
  "groups catch old/new attribute error");

mustFail(c2,[{...source[0],payload:p(999,"VND","ONLINE")}],"EVENT_CONFLICT","N01");
mustFail(c2,[event("n02","k1",2,"SET",p(120000,"VND","ONLINE"))],"VERSION_SEQUENCE","N02");
mustFail(c2,[event("n03","k1",5,"SET",p(120000,"VND","ONLINE"))],"VERSION_SEQUENCE","N03");
mustFail(c2,[event("n04","k3",4,"REMOVE",null)],"MISSING_ROW","N04");
mustFail(c2,[event("n05","k1",4,"ADD",p(1,"VND","ONLINE"))],"MODE","N05");
mustFail(c2,[{...event("n06","k1",4,"REMOVE",null),key:K.k1.slice(1)}],"KEY","N06");
mustFail(c2,[event("n07","k1",4,"SET",p("110000","VND","ONLINE"))],"PAYLOAD_AMOUNT","N07");
mustFail(c2,[event("n08","k1",4,"SET",p(110000,["VND"],"ONLINE"))],"PAYLOAD_CURRENCY","N08");
mustFail(c2,[event("n09","k1",4,"SET",null)],"PAYLOAD_SHAPE","N09");
mustFail(c2,[event("n10","k1",4,"REMOVE",p(0,"VND","ONLINE"))],"PAYLOAD_SHAPE","N10");
mustFail(c2,[event("n11","k1",4,"BEFORE",p(-110000,"VND","ONLINE"))],"MODE","N11");
mustFail(c2,[event("n12a","k7",2,"SET",p(777,"VND","STORE")),
  event("n12b","k1",4,"SET",p(null,"VND","ONLINE"))],"PAYLOAD_AMOUNT","N12 batch atomicity");
mustFail(c2,[event("n13","k1",4,"SET",p(Number.MAX_SAFE_INTEGER+1,"VND","ONLINE"))],
  "PAYLOAD_AMOUNT","N13");
mustFail(c2,[event("n14","k1",4,"SET",p(110000,"VND","online"))],"PAYLOAD_CHANNEL","N14");
mustFail(c2,[event("n15","k1",true,"SET",p(110000,"VND","ONLINE"))],"VERSION_FIELD","N15");
mustFail(c2,[{...event("n16","k1",4,"REMOVE",null),key:["SIM_A",100,"1000","2026","0L","9001","001"]}],
  "KEY","N16");
const sparseKey=[...K.k1]; delete sparseKey[3];
mustFail(c2,[{...event("n17","k1",1,"SET",p(1,"VND","ONLINE")),key:sparseKey}],
  "KEY","N17 missing array slot");
ok(JSON.stringify({baseline,source})===inputBefore,"original fixture unchanged");
console.log(`PASS ${checks} checks; 14 deliveries / 12 applied / 2 duplicate; `+
  `6 current / 8 ever keys / 18 contributions; VND155000 / USD10000 minor`);
```

### 8.2. Đọc đúng kết quả PASS

PASS chứng minh các phép xử lý thuần bộ nhớ trên đúng fixture và các ca âm khai báo. Nó không chứng minh nguồn đầy đủ, schema SAP thực tương thích, quyền được cấp, transaction SAP nguyên tử, delta không hết retention, request được phục hồi hoặc báo cáo có hiệu năng đạt yêu cầu.

Ledger chỉ lưu phần đóng góp do hàm lab tạo. Mỗi dòng có event ID và sourceVersion để chỉ ra old/new nào liên quan; nó không phải nội dung thực của change log SAP. Receipt giữ ảnh lab đã giao; không phải một chính sách lưu raw đã được phê duyệt cho dữ liệu thật.

Nhận diện replay ở đây so nội dung logic chuẩn hóa, không so byte mạng. Receipt là bản sao object trong bộ nhớ, không phải kho raw byte bất biến. Ca rejected không được thêm vào journal của batch bị từ chối; oracle chỉ kiểm mã lỗi và đầu vào không đổi, không chứng minh lưu lỗi bền vững.

Validator kiểm hình dạng và kiểu của bảy thành phần K, không có allowlist source/client/company và không chứng minh phạm vi truy cập. Các namespace cụ thể trong fixture là đầu vào đã cấp của bài; không suy rằng mọi K ngoài scope thật đều được oracle chặn. Muốn kiểm cổng phạm vi phải có hợp đồng và ca thử riêng, không thay nó bằng kết quả khớp của fixture này.

Với JavaScript array, `length=7` không tự bảo đảm đủ bảy phần tử: thao tác `delete key[3]` tạo một slot khuyết mà `key.every(...)` bỏ qua. Vì vậy guard kiểm từng index bắt buộc có phần tử riêng trước khi kiểm kiểu chuỗi; N17 xác nhận khóa khuyết bị từ chối thay vì biến thành một K mới khi serialize. Đây là kiểm schema của object lab, không phải lỗi được khẳng định tồn tại trong dữ liệu SAP.

`BigInt` chỉ dùng khi cộng trong oracle để tránh tổng số nguyên bị làm tròn. Payload vào vẫn phải là số nguyên an toàn của JavaScript. Đây không phải mô tả kiểu DEC hoặc xử lý overflow vật lý của aDSO. Các field có tỷ lệ, chuyển đổi tiền tệ, quantity/unit, non-additive key figure hoặc MIN/MAX cần hợp đồng và bài kiểm khác.

### 8.3. Vì sao kiểm cả trạng thái lẫn ledger?

Nếu chỉ kiểm current state, một bước phát thay đổi sai vẫn có thể làm consumer phía sau sai. Nếu chỉ kiểm net ledger ở grand total, lỗi channel hoặc bù trừ hai K vẫn lọt. Bài vì vậy kiểm ba đường độc lập:

1. C2 theo toàn bộ khóa và payload so với literal độc lập.
2. C2 theo company/currency/channel, gồm count và amount.
3. C0 cộng ledger thay đổi so với các nhóm C2.

Điểm cắt C1 bắt lỗi đổi channel e3 trước khi k3 bị xóa ở C2. Chỉ kiểm cuối kỳ có thể bỏ lỡ một lỗi trung gian tình cờ hết ảnh hưởng sau đó.

## 9. Ba kiểu nguồn độc lập không được trộn thành một luồng

### 9.1. Nguồn chỉ gửi after image

Ví dụ độc lập A: một K có trạng thái 100.000, nguồn gửi 120.000 rồi 110.000. Current state mong muốn là 110.000. Một bộ tiêu thụ tổng muốn nhận +20.000 rồi -10.000 phải có đủ old state hoặc một bước đã xác minh tạo thay đổi tương đương.

Không thể suy phần tăng từ mỗi after image riêng lẻ nếu bỏ mất đường cơ sở. Không thể suy ảnh trước của k3 ở e3 nếu chỉ còn payload ONLINE mới và không giữ trạng thái STORE cũ. Không lấy “file gần nhất” làm old nếu chưa có bằng chứng cùng scope/cut và đầy đủ.

### 9.2. Nguồn gửi cặp before/after

Ví dụ độc lập B có hợp đồng **đóng góp đã có dấu**: trạng thái cũ 100.000 ONLINE, mới 120.000 STORE. Cặp đúng cho tổng theo channel là ONLINE -100.000 và STORE +120.000. Hai dòng thuộc cùng một thay đổi, không phải hai chứng từ.

Trong một hồ sơ cặp ảnh, cần xác định cách biết cặp đầy đủ và cùng thay đổi. Nếu chỉ có một vế, bài không đề nghị tự commit nửa cặp. Cần giữ bằng chứng thiếu và quyết định xử lý theo cơ chế đã được xác minh; không giả định source luôn giao hai dòng liền nhau hoặc cùng packet.

Đặt nhãn BEFORE vào hàm SET/REMOVE của lab bị từ chối có chủ ý. Muốn kiểm nguồn kiểu cặp phải có bộ diễn giải riêng và oracle riêng, thay vì đổi nhãn cho qua schema. Tên “before” không tự nói payload đã âm hay còn là old amount chưa áp dấu.

### 9.3. Nguồn chỉ gửi additive

Ví dụ độc lập C: baseline 100.000, event a1 tăng 20.000, event a2 giảm 10.000. Tổng đúng 110.000. Nếu a1 bị cộng lần hai thành 130.000; nếu overwrite bằng a2 thì thành -10.000. Đây là hai lỗi khác nhau.

Một additive bằng 0 không đủ diễn đạt việc chuyển cả 100.000 từ ONLINE sang STORE, trừ khi hợp đồng có thêm thông tin cần thiết. Cũng không tự chứng minh dòng còn tồn tại hay đã bị xóa. Do đó, chỉ “số tăng thêm” có thể đủ cho một chỉ tiêu nhất định nhưng không đủ để xây current-state ở grain chứng từ.

Ba ví dụ A/B/C là **ba đầu vào độc lập** diễn giải cùng một ý tưởng thay đổi, không cộng tất cả amount của ba ví dụ vào nhau. Không chồng after image và cặp triệt tiêu của chính nó như thể đó là các nghiệp vụ riêng.

## 10. Xử lý ngoại lệ bằng hồ sơ bằng chứng

### 10.1. Ma trận quyết định trên giấy

| Tình huống | Điều phải phân biệt | Kết luận phù hợp trong bài |
|---|---|---|
| Cùng event ID, cùng payload | Một lần giao mới của cùng thay đổi | DUPLICATE; giữ receipt nhưng không tăng state/ledger |
| Cùng event ID, khác amount | Replay hay xung đột danh tính | Từ chối, không chọn bản nhận sau |
| Event mới, payload giống trạng thái | No-op về số liệu hay replay | Vẫn là event nếu version hợp lệ |
| SET version cũ sau delete | Ảnh trễ hay tái tạo thật | Từ chối trong lab; tái tạo phải có version kế tiếp |
| REMOVE cho K vắng | Xóa lại, thiếu baseline hay thiếu ảnh trước | Không tự coi đạt; lab từ chối MISSING_ROW |
| Không có before amount | Delete key-only hay ảnh thiếu | Theo hợp đồng mode; không tự điền zero |
| Snapshot mới thiếu K | Delete hay file chưa đủ/filter đổi | Chưa được suy delete khi thiếu completeness/scope |
| Mode ngoài tập đã chốt | Loại ảnh mới hay lỗi mapping | Giữ là chưa diễn giải được, không mặc định SET |

Các quyết định này minh họa cách không che khuất tình trạng thiếu bằng chứng. Chúng không là cấu hình error handling SAP. Một quy trình thật có thể có cơ chế lỗi và phục hồi khác nhưng vẫn phải giữ ranh giới ý nghĩa.

### 10.2. Tính lại và phát lại không cùng một việc

Tính lại current state từ một snapshot đã xác minh là một bài toán khác với giao lại cùng event. Khi thay baseline, phải chốt lại scope, cut và quan hệ với các delta tiếp theo. Không trộn baseline mới vào journal cũ bằng SUM để “bù thiếu”.

Trong fixture, seed chỉ chạy một lần cho C0. Hai replay cuối chỉ là e1 và e6 đã biết. Không có thao tác reset watermark, xóa queue, tái khởi tạo subscription hay chạy lại request SAP. Những việc đó cần một quy trình riêng và không được suy ra từ kết quả lab.

### 10.3. Lưu được nhiều hơn không có nghĩa được giữ vô hạn

Raw payload, current state, ledger và receipt phục vụ các mục đích khác nhau và có thể chứa dữ liệu nhạy cảm khác nhau. Thiết kế lưu bằng chứng cần chủ sở hữu, phạm vi người được xem và điều kiện lưu/xóa được phê duyệt. Không mở quyền xem chứng từ gốc chỉ vì báo cáo tổng hợp đã được chia sẻ.

Một mô hình có thể đối chiếu được hôm nay nhưng không còn tái tạo được ảnh trước sau khi artifact hết vòng đời. Hợp đồng bàn giao phải nói rõ điều đó thay vì hứa truy vết vĩnh viễn. Bài không đặt ra một thời hạn pháp lý, cũng không đề nghị thay đổi retention hoặc housekeeping thực.

### 10.4. Đừng dùng ảnh thiếu để chứng minh xóa hoặc phục hồi

**Snapshot Support** của Standard aDSO dành cho FULL hiện trạng, không phải bằng chứng rằng một file bất kỳ đã đầy đủ. Phục hồi trạng thái trước request đã activation trong mô hình Standard được gắn với **Write Change Log**; không suy Data Mart có cùng khả năng hoặc có log là phục hồi tùy ý được. Bài chỉ đọc điều kiện thiết kế, không bật thuộc tính hay thử rollback. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Phản chứng **độc lập với IMAGE-LAB-v1**: active có A=100 và B=50 cùng đơn vị; file mới chỉ có A=120. Nếu có bằng chứng FULL đầy đủ cùng scope/cut, sự vắng B mới là ứng viên xóa theo cơ chế đã xác minh. Nếu thiếu partition chứa B, chưa thể kết luận xóa; snapshot hoàn chỉnh sau đó có A=120/B=50 sẽ cho tổng 170, không phải 120. Trong lúc thiếu bằng chứng, ghi kết quả mới chưa đủ để thay snapshot chuẩn, không tự xóa B và cũng không gọi trạng thái trộn A mới/B cũ là snapshot nguồn đã xác minh.

## 11. Tổ chức một gói kiểm chứng có thể bàn giao

### 11.1. Danh mục artifact cho IMAGE-LAB-v1

Một gói kiểm chứng đủ dùng cho bài này gồm:

1. Hợp đồng grain/K và schema SET/REMOVE, nêu rõ đây là lab.
2. Snapshot C0 cùng phạm vi và giả định đầy đủ.
3. Mười hai event độc lập và thứ tự áp dụng; hai delivery replay được ghi riêng.
4. Snapshot kỳ vọng C1/C2 cùng các tổng theo đơn vị.
5. Journal 14 lần nhận, không dùng journal làm tổng tiền.
6. Ledger 18 dòng đóng góp, giữ trước/sau và rowDelta.
7. Kết quả đối chiếu từng K, từng nhóm và baseline cộng ledger.
8. Danh sách ca âm, mã lỗi lab, trạng thái đầu vào trước/sau không đổi.
9. Phần chưa kiểm: source thực, runtime, quyền, độ bền, đồng thời và hiệu năng.

Không đặt mọi artifact vào một bảng phẳng rồi SUM amount của cả raw, state và ledger. Một amount có thể xuất hiện ở nhiều vai trò và việc cộng chồng là đếm lặp có hệ thống.

### 11.2. Những câu hỏi cần giải quyết trước khi nói “đã chọn cách lưu”

- Nếu nguồn chỉ đưa trạng thái mới, bước nào được giao giữ trạng thái cũ đáng tin để tạo thay đổi?
- Khi channel đổi, bằng chứng nào giữ channel cũ cho phần loại?
- Khi một dòng âm bị xóa, ai chịu trách nhiệm áp dấu triệt tiêu đúng một lần?
- Khi delivery lặp, danh tính nào giúp phân biệt với một event mới cùng amount?
- Consumer cần current state hay phần đóng góp; có đang nhận nhầm artifact không?
- Những gì chưa được source chứng minh đang được ghi là giả định ở đâu?

Các câu hỏi này quan trọng hơn việc chỉ đánh dấu có/không một bảng change log. Một kiến trúc đạt mục tiêu khi người khác giải thích lại được mọi biến động từ chứng từ đến báo cáo trong phạm vi được phép, không chỉ khi tải không báo lỗi.

## 12. Sản phẩm mẫu: hồ sơ chọn cách lưu IMAGE-LAB-v1

### 12.1. Bối cảnh, đầu vào và đầu ra hoàn chỉnh

Một nhóm báo cáo cần hiện trạng theo dòng chứng từ và giải thích được biến động theo company/currency/channel. Nhóm chỉ có fixture C0, mười hai event ở mục 6 và hai replay cuối; chưa có provider/release hoặc tenant SAP thật. Sản phẩm cần bàn giao là quyết định logic cùng bằng chứng tính, không phải cấu hình aDSO đã được chấp thuận.

Hồ sơ mẫu dưới đây kết nối toàn bộ đầu vào, lựa chọn lưu và kết quả. Các bảng ở mục 6–7 là phần chi tiết của hồ sơ, không phải các dữ liệu cần tự tạo thêm.

```text
Artifact: IMAGE-LAB-v1 / quyết định lưu ảnh và đối chiếu tại C2.
Owner giả lập: Nhóm mô hình dữ liệu; người rà soát: Nhóm báo cáo lab.
Nguồn: SYNTHETIC_STATE_SOURCE/v1; SIM_A/SIM_B, client 100, năm 2026, ledger 0L.
Grain: một trạng thái dòng chứng từ; K gồm source/client/company/year/ledger/doc/item.
Hợp đồng nguồn: SET đủ payload; REMOVE chỉ K/version với payload=null.
Dấu: amount đã có dấu nghiệp vụ; ledger áp dấu đóng góp đúng một lần.
Thứ tự: version kế tiếp trên K, kể cả sau xóa; event ID gắn nội dung chuẩn hóa.
Artifact nhận: receipt sao object lab, giữ event, quyết định và raw logic đã giao.
Artifact trạng thái: current theo K, versions gồm cả K đã xóa.
Artifact thay đổi: ledger old/new giữ sourceVersion, currency, channel, rowDelta/amountDelta.
C0: 6 K hiện hữu, 240000 VND, 12500 USD-cent.
C1: 6 K hiện hữu, 185000 VND, 10000 USD-cent.
C2: 6 K hiện hữu/8 K từng xuất hiện, 155000 VND, 10000 USD-cent.
Nhóm C2: 1000/VND/ONLINE=3 dòng/125000; 1000/VND/STORE=2/30000.
Nhóm C2 còn lại: 1000/USD/STORE=1 dòng/10000; company 2000 không còn dòng.
Lần nhận/sự kiện: 14 receipt, 12 applied, 2 duplicate; ledger 18 dòng.
Snapshot C2 chi tiết: k1=110000 VND; k2=-15000 VND; k5=10000 USD-cent.
Phần còn lại: k6=30000 VND; k7=0 VND; k8=30000 VND; k3/k4 vắng.
Đối chiếu: toàn K/version/payload khớp literal; C0 cộng ledger khớp nhóm C2.
Ca biên: zero được giữ; e11 hợp lệ dù payload không đổi; replay không áp lại.
Lỗi hợp đồng: từ chối batch trên bản sao; không tự sửa mode, K, dấu hay version.
Kết luận: PASS logic trên fixture; không phải chứng nhận vận hành SAP.
Chưa xác minh: provider/release, mapping recordmode, quyền, đầy đủ nguồn, runtime.
Chưa xác minh tiếp: lưu bền, đồng thời, retention, rollback và hiệu năng thực.
```

### 12.2. Vì sao thiết kế như vậy?

1. **Giữ ba artifact riêng vì ba câu hỏi khác nhau.** Receipt giải thích đã nhận gì, current trả lời đang có gì, ledger giải thích nhóm tăng/giảm bao nhiêu. Cộng amount của cả ba sẽ đếm lặp; lấy current làm lịch sử sẽ mất replay và old state.
2. **Giữ old channel và dấu gốc vì thay nhóm không đổi grand total.** e3 cần loại STORE 50000 và thêm ONLINE 50000; e2 cần loại số âm thành đóng góp dương. Chỉ giữ after image hoặc chỉ giữ trị tuyệt đối làm mất thông tin cần chứng minh.
3. **Tách K, event và version vì replay khác sửa hợp lệ.** e1 cũ cùng ID/payload vẫn DUPLICATE khi đã đến C2, trong khi e11 là sự kiện mới. Version đã xóa bảo vệ trường hợp tái tạo k8 khỏi ảnh cũ; đây là hàng rào lab, không tự chứng minh bảo đảm nguồn SAP.
4. **Giữ kỳ vọng literal và cut trung gian vì kiểm cuối kỳ có thể che lỗi.** Lỗi channel k3 phải lộ ở C1 trước khi e12 xóa dòng. Lỗi bù trừ k1/k2 có thể qua cả group total nhưng không qua full-row signature.
5. **Chỉ chốt lựa chọn vật lý sau bằng chứng sản phẩm.** Vai trò logic current và ledger phù hợp câu hỏi báo cáo; việc hiện thực bằng Standard có Write Change Log hay một luồng được hỗ trợ khác còn tùy cấu hình/release đã xác minh. Không ánh xạ ledger 18 dòng thành lời hứa change log SAP có đúng 18 dòng.

### 12.3. Nhánh ngoại lệ và tiêu chí nghiệm thu

Nếu nhận cùng e1 nhưng amount=999, hồ sơ kết luận EVENT_CONFLICT trên batch lab, không chọn bản nhận sau. Nếu chỉ có file FULL thiếu partition, kết luận thiếu bằng chứng đầy đủ, không suy dòng vắng là REMOVE. Hai nhánh khác nguyên nhân nên giữ riêng quyết định, đầu vào tham chiếu và artifact còn thiếu; không gọi cả hai là “đã xử lý delta”.

| # | Given | When | Then |
|---|---|---|---|
| 1 | C0 và đủ e1–e12 theo hợp đồng | Tính C1/C2 trên bản sao | Đạt 6/6 dòng, 185000/155000 VND và 10000 USD-cent; toàn K/payload đúng mục 7 |
| 2 | e3 đổi STORE sang ONLINE, amount=50000 | Tạo hai vế đóng góp | STORE giảm 50000/count 1; ONLINE tăng 50000/count 1; grand total không đổi |
| 3 | Đã xử lý C2 | Nhận lại đúng e1/e6 | Receipt tăng 2; applied vẫn 12, state 6 và ledger 18 không đổi |
| 4 | e5 tạo zero và e11 không đổi payload | Đối chiếu K/event/ledger | k7 tồn tại; e11 có trong seen, giữ hai vế theo kỳ vọng lab |
| 5 | Kết quả có k1 giảm 10000/k2 tăng 10000 | So với snapshot độc lập | Tổng/nhóm có thể khớp nhưng full-row FAIL; không nghiệm thu chỉ vì SUM đúng |
| 6 | Batch có một SET hợp lệ rồi amount=null | Kiểm hợp đồng và áp batch lab | PAYLOAD_AMOUNT; fingerprint đầu vào không đổi; không suy atomicity SAP |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| SUM 120000 sau baseline 100000 như khoản tăng | Nhầm after với additive, current thành 220000 | Ghi semantics nguồn trước; after thay trạng thái thành 120000, chênh là 20000 |
| Đảo amount loại của e2 thêm lần nữa | Nhầm dấu nghiệp vụ với dấu đóng góp; net sai -35000 thay vì +5000 | Giữ old=-20000; áp sign=-1 đúng một lần, amountDelta=+20000 |
| Dùng channel mới cho cả old/new | Xóa dấu vết STORE của e3, tổng vẫn đúng nhưng nhóm sai | Phần loại lấy old.channel=STORE; phần thêm lấy new.channel=ONLINE |
| Dedup chỉ document/item hoặc cùng amount | Gộp k1/k4/k6 hoặc bỏ e11 hợp lệ | Dùng K đủ namespace; so replay bằng event ID và payload chuẩn hóa |
| Bỏ k7 vì tiền zero, coi zero là delete | SUM không đổi nhưng count/tập K mất dòng | Giữ zero trong state và rowDelta; chỉ REMOVE hợp lệ mới xóa K |
| Coi 18 ledger là 18 ảnh nguồn hoặc 14 chứng từ | Cộng lẫn đơn vị đếm, gây báo cáo sai và truy vết nhầm | Ghi riêng 14 receipt/12 event/8 ever K/6 current/18 contribution |
| Suy xóa từ FULL thiếu partition | Thiếu bằng chứng completeness/scope, xóa cả dòng nguồn vẫn có | Giữ kết luận chưa đủ; đối chiếu manifest và snapshot cùng cut trước diễn giải |
| Dùng PASS oracle như chấp thuận load/rollback | Đồng nhất hàm bộ nhớ với BW và vòng đời dữ liệu thật | Ghi phạm vi PASS lab; yêu cầu bằng chứng release/quyền/runtime riêng, không thử vận hành trong bài |

## Bài thực hành

### Bài 1. Tách ba loại danh tính

Dùng bảng K, C0 và danh sách event. Xác định: số document khác nhau tại C0; số K tại C0; số K từng xuất hiện đến C2; số K hiện tại C2; số event duy nhất; số delivery. Giải thích vì sao document/item không đủ phân biệt k1, k4 và k6.

**Đầu ra:** Bảng sáu đại lượng kèm đơn vị đếm, và hai ví dụ va chạm namespace không được gộp.

### Bài 2. Tính trạng thái qua hai cut

Từ C0, tự áp e1–e6 rồi e7–e12. Ghi số dòng, VND và USD riêng tại mỗi cut. Nêu rõ vì sao e2 làm tổng VND tăng dù cả số cũ và số mới đều âm. Không đọc đáp án trước khi tính.

**Đầu ra:** Hai hàng C1/C2 với count và tổng tách currency, phép tính net của e2 và quy đổi USD-cent sang USD theo lab.

### Bài 3. Kiểm đổi nhóm

Tại C1, giả sử bộ xử lý giữ k3 ở STORE thay vì ONLINE. Tính sai lệch của hai nhóm VND theo channel, cho biết grand total có phát hiện được không, và nêu artifact nào cần giữ để chứng minh channel cũ/mới.

**Đầu ra:** Bảng đúng/sai cho ONLINE và STORE gồm count/amount, cùng kết luận phép kiểm nào phát hiện lỗi.

### Bài 4. Kiểm dấu của ảnh loại

Viết các đóng góp của e2, e4 và e6 theo company/currency/channel. Với từng event, ghi rõ rowDelta và amountDelta. Chỉ ra lỗi khi đảo dấu phần loại của e2 hai lần.

**Đầu ra:** Năm hàng đóng góp có dấu, net riêng từng event và mức sai lệch của trường hợp đảo hai lần.

### Bài 5. Zero và sự kiện không đổi payload

Giả sử consumer bỏ k7 vì amount=0 và bỏ e11 vì payload không đổi. Cho biết điều gì sai trong current-state count, tập event và số ledger theo hợp đồng lab. Phân biệt lỗi ảnh hưởng số tiền với lỗi ảnh hưởng bằng chứng.

**Đầu ra:** Ba số đếm thực tế so với kỳ vọng, chỉ rõ hai thao tác bỏ độc lập; giải thích vì sao net tiền không đủ kết luận đạt.

### Bài 6. Phân loại ca ngoại lệ

Không chạy mã trước. Dự đoán mã lỗi cho: nhận e1 cùng ID nhưng amount=999; event mới version 2 ở k1 sau C2; REMOVE mới version 4 ở k3; SET có currency=["VND"]; batch có SET hợp lệ ở k7 rồi SET amount=null ở k1. Giải thích batch đầu vào có được phép thay đổi một phần không.

**Đầu ra:** Năm mã lỗi theo đúng thứ tự và một tiêu chí fingerprint trước/sau cho batch; nêu giới hạn kết luận đối với SAP.

### Bài 7. Tổng đúng nhưng dòng sai

Từ C2, giảm k1 10.000 và tăng k2 10.000, giữ nguyên K/channel/currency. Nêu các phép kiểm grand total, group total và full-row nào còn khớp, phép nào phải báo sai. Sau đó xét mất hẳn k7 và so sánh vì sao chỉ SUM vẫn chưa đủ.

**Đầu ra:** Ma trận hai biến thể độc lập × các phép kiểm, kèm khóa sai hoặc mất và quyết định nghiệm thu.

### Bài 8. Lựa chọn hợp đồng ảnh

Nhóm khác chỉ đưa một file có cột `operation`, `document`, `amount`, `channel`, không có mô tả provider, source/client, dấu, completeness hoặc thứ tự. Viết một phiếu chưa đủ bằng chứng tối đa 12 dòng: nêu những gì còn thiếu, ba kết luận không được phép đưa ra và artifact cần bổ sung trước khi chọn cách lưu trong aDSO. Không yêu cầu thông tin bí mật hoặc tự thử kết nối.

**Đầu ra:** Một phiếu có phạm vi, thông tin thiếu, ba kết luận bị giữ lại và artifact cần bổ sung; không có thao tác vận hành hoặc bí mật kết nối.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho tám bài thực hành</summary>

### Bài 1

C0 có ba document khác nhau: 9001, 9002, 9003, nhưng có sáu K. Đến C2 có tám K từng xuất hiện, sáu K còn hiện hữu, 12 event duy nhất và 14 delivery. k1 khác k4 ở company, khác k6 ở source. Tách receipt khỏi event, và event khỏi K, mới giải thích được replay và sửa nhiều lần cùng chứng từ.

### Bài 2

C1=(6 dòng;185000 VND;10000 USD-cent); C2=(6;155000;10000). e2 thay -20000 bằng -15000 nên tăng net 5000. USD tương ứng 100,00 USD ở cả C1/C2. Không cộng các số của hai tiền tệ và không gọi 14 delivery là 14 dòng hiện tại.

### Bài 3

C1 đúng có ONLINE VND 185000/4 dòng và STORE VND 0/1 dòng zero. Nếu k3 ở STORE: ONLINE 135000/3 dòng, STORE 50000/2 dòng. Grand total VND vẫn 185000 nên không phát hiện. Giữ old/new payload gắn đúng K/event; phần loại của e3 phải mang STORE và phần thêm phải mang ONLINE.

### Bài 4

- e2: loại k2 cũ ở company1000/VND/ONLINE, rowDelta=-1, amountDelta=+20000; thêm mới rowDelta=+1, amountDelta=-15000; net+5000.
- e4: loại company2000/VND/ONLINE, rowDelta=-1, amountDelta=-80000; không có vế thêm.
- e6: loại company1000/USD/STORE, rowDelta=-1, amountDelta=-12500; thêm rowDelta=+1, amountDelta=+10000; net-2500 cent.

Đảo dấu phần loại e2 hai lần biến +20000 thành -20000, làm net thành -35000 thay vì +5000. Lỗi chênh 40000 VND không phải một giao dịch mới.

### Bài 5

Ở biến thể chỉ bỏ k7 khỏi current cuối, current còn 5 thay vì 6 nhưng tổng tiền không đổi. Ở biến thể độc lập dedup e11 theo payload và không tạo hai vế của nó, unique applied còn 11 thay vì 12 và ledger còn 16 thay vì 18; net tiền vẫn không đổi. Đây không có nghĩa mọi hệ thống thực bắt buộc tạo hai dòng no-op; đó là kỳ vọng cụ thể của ledger lab cần được giữ nhất quán.

### Bài 6

Lần lượt: EVENT_CONFLICT; VERSION_SEQUENCE; MISSING_ROW; PAYLOAD_CURRENCY; PAYLOAD_AMOUNT cho batch. Hàm applyBatch chạy trên bản sao nên cả SET đầu batch hợp lệ cũng không làm đầu vào đổi khi vế sau lỗi. Không suy kết quả này thành xác nhận atomicity của request SAP.

### Bài 7

Grand total và group total vẫn khớp vì hai thay đổi bù nhau trong cùng nhóm. Full-row signature phải khác ở hai K. Mất k7 cũng giữ SUM VND nhưng đổi count/tập khóa. Do đó cần kiểm tập K, giá trị theo K và các bucket có count, không chỉ một tổng tiền.

### Bài 8

Một phiếu hợp lệ có thể ghi: “Chưa đủ bằng chứng xác định cách lưu ảnh. Thiếu namespace/source/client, grain/K, provider/release và phạm vi file. Thiếu semantics operation, quy ước dấu và đơn vị amount. Thiếu tính đầy đủ của snapshot hoặc hợp đồng delta, thứ tự và nhận diện replay. Chưa thể kết luận operation=after image; chưa thể coi dòng vắng là delete; chưa thể SUM amount như phần tăng. Cần hồ sơ nguồn đã được phép chia sẻ, mẫu raw/envelope tổng hợp và snapshot cùng scope/cut để kiểm. Chưa có kết nối, tải hoặc activation SAP nào được thực hiện.”

</details>

## Câu hỏi tự kiểm tra

1. Có before image trong change log có chứng minh chính nguồn đã gửi before image không? Vì sao?
2. Vì sao xóa dòng âm có thể làm tổng tăng, nhưng vẫn không phải nghiệp vụ ghi nợ mới?
3. Một mode blank và mode không biết có được gom chung thành SET cho tiện không?
4. Vì sao old/new cần giữ cả thuộc tính nhóm, không chỉ chênh lệch amount?
5. Một bảng current hoàn toàn khớp có đủ chứng minh consumer nhận delta đúng không?
6. Cần phân biệt hai điều gì khi nói request đã activation có thể rollback nhờ change log?
7. Oracle PASS nhưng không có metadata provider/release thật. Hồ sơ được kết luận đến đâu và phải giữ phần nào chưa xác minh?

<details>
<summary>Mở đáp án và giải thích cho bảy câu tự kiểm tra</summary>

1. Không. Activation của mô hình Standard có Write Change Log có thể tạo ảnh trước/sau từ trạng thái đích cũ và dữ liệu mới. Muốn biết nguồn gửi gì phải xem ảnh nguồn/envelope đúng phạm vi, không suy ngược từ artifact được tạo sau xử lý.
2. Loại một đóng góp -20000 cần cộng +20000 vào tổng. Đây là dấu triệt tiêu của phép tổng hợp, không thay bản chất chứng từ nguồn; phải giữ hai lớp dấu để không đảo hai lần.
3. Không. Blank có semantics after image trong hợp đồng áp dụng, còn unknown là chưa biết cách diễn giải. Gộp chúng làm mất thông tin và có thể áp sai phép toán; nhãn SET trong lab không phải mặc định cho mọi provider SAP.
4. Vì nhóm cũ và nhóm mới có thể khác trong khi net amount bằng không. Cần loại đóng góp ở nhóm cũ và thêm ở nhóm mới; chỉ một số chênh lệch 0 không giải thích được chuyển STORE sang ONLINE.
5. Không. Ledger có thể sai channel, dấu hoặc thiếu/thừa đóng góp dù current đúng. Phải so từng đóng góp với manifest độc lập và kiểm baseline cộng ledger bằng nhóm snapshot, không chỉ so đích current.
6. Phải phân biệt điều kiện cấu hình được tài liệu nêu cho **Standard có Write Change Log** với khả năng phục hồi thực của chuỗi request/đích và vòng đời bằng chứng cụ thể. Có log không tự chứng minh mọi thao tác đều an toàn; càng không được suy Data Mart có cùng cách phục hồi.
7. Chỉ kết luận hàm và kỳ vọng trên fixture đã kiểm đạt. Provider/release, mapping SAP, đầy đủ nguồn, quyền, runtime, lưu bền, đồng thời, retention và hiệu năng vẫn chưa xác minh; không dùng PASS để tự kết nối hoặc phát hành mô hình.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ phân biệt ảnh nguồn, current state, ledger và receipt; ghi rõ câu hỏi từng artifact trả lời.
- [ ] Grain và bảy thành phần K đã chốt; source/client/company/ledger không bị bỏ chỉ vì document giống nhau.
- [ ] Semantics từng mode, dấu nghiệp vụ, dấu đóng góp và thứ tự được ghi riêng; unknown không bị đổi ngầm thành after.
- [ ] Baseline C0 và các cut dùng cùng scope; giả định đầy đủ lab không bị ghi thành bằng chứng nguồn SAP thật.
- [ ] C1/C2 đạt 6/6 dòng, 185000/155000 VND và 10000 USD-cent, không có tổng chéo tiền tệ.
- [ ] Full-row C2 khớp đúng K/version/payload; k3/k4 vắng, k7 zero tồn tại và k8 được tái tạo đúng version 3.
- [ ] Phần loại của e3 giữ STORE, phần thêm giữ ONLINE; e2 loại số âm thành amountDelta dương đúng một lần.
- [ ] Phân biệt 14 receipt, 12 applied, 2 duplicate, 8 ever K, 6 current và 18 contribution; e11 không bị dedup bằng payload.
- [ ] Ledger khớp từng dòng manifest và C0 cộng ledger khớp nhóm C2; ca bù trừ, mất zero và sai nhóm đều bị phát hiện.
- [ ] Các ca âm trả đúng mã lỗi lab; batch lỗi không đổi fingerprint đầu vào, không suy atomicity của SAP.
- [ ] FULL thiếu partition hoặc khác scope không được dùng suy delete; điều kiện rollback Standard có Write Change Log không bị áp sang Data Mart.
- [ ] Hồ sơ tách PASS lab khỏi quyền và runtime chưa xác minh; raw/envelope có phạm vi xem và vòng đời được phê duyệt nếu hiện thực trên dữ liệu thật.

## Tài liệu tham khảo

Các nguồn sau dùng cho khái niệm và ranh giới sản phẩm. IMAGE-LAB-v1, schema SET/REMOVE, version, receipt, mã lỗi và mọi số liệu là thiết kế tổng hợp riêng của bài. Trang `latest` có thể thay đổi; hồ sơ triển khai phải đối chiếu release thật thay vì coi link hiện tại là bằng chứng hỗ trợ mọi hệ thống.

1. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): record modes, serialization và quan hệ giữa dạng ảnh/cách cập nhật.
2. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key, inbound/active/change log và các hành vi key figure.
3. [SAP Learning — Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ví dụ ảnh thay đổi được tạo khi activation cập nhật cùng semantic key.
4. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): tính 0RECORDMODE từ thông tin ODP theo đường mapping phù hợp.
5. [SAP Help — Delta Process](https://help.sap.com/saphelp_em900/helpdata/en/4f/18f6aa3fca410ae10000000a42189d/content.htm?no_cache=true): tài liệu nền tảng lịch sử về after/before/reverse/delete và ký hiệu record mode; không dùng như chứng nhận runtime BW/4HANA của một release cụ thể.
6. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): phạm vi Standard có Write Change Log, Snapshot Support và giới hạn suy diễn giữa các cấu hình aDSO.
