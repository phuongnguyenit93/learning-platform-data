# Thiết kế quy tắc đặt tên và quản lý đối tượng kho

> **Trọng tâm bài học:** thiết kế quy tắc tên và sổ đăng ký để nhận diện đúng đối tượng BW/4HANA, theo dõi chủ sở hữu, vòng đời và phụ thuộc. **Nguyên tắc cốt lõi:** tách giới hạn SAP theo loại/release khỏi quy ước dự án, đồng thời chỉ chấp nhận đề nghị đổi nhãn khi định danh, tham chiếu và hợp đồng số liệu được bảo toàn.

## Mục tiêu học tập

- Phân biệt tên kỹ thuật, mô tả hiển thị, loại đối tượng, namespace và định danh trong một sổ đăng ký.
- Tách giới hạn do SAP công bố khỏi quy ước nội bộ của dự án.
- Thiết kế hồ sơ quản lý gồm package, InfoArea, người chịu trách nhiệm, vòng đời và tham chiếu phụ thuộc.
- Xét một đề nghị đổi nhãn, đổi tên kỹ thuật hoặc ngừng sử dụng dựa trên bằng chứng khác nhau.
- Đối chiếu một inventory tổng hợp và báo cáo doanh thu nhỏ bằng kết quả kỳ vọng xác định trước.

## 1. Bối cảnh và phạm vi

Một báo cáo có thể vẫn mang nhãn “Doanh thu” trong khi đối tượng phía dưới đã đổi nguồn, chủ sở hữu hoặc cách tính. Ngược lại, chỉnh nhãn cho dễ hiểu không nhất thiết làm thay đổi định danh kỹ thuật. Quản lý đối tượng kho phải phân biệt được hai tình huống này trước khi đánh giá tác động tới số liệu.

Trong module SAP Data Analytics, hồ sơ này giúp lần theo sản phẩm dữ liệu từ chứng từ nguồn tới đối tượng BW/4HANA và đầu ra phân tích. Tên rõ ràng không thay thế kiểm tra công thức, đơn vị, phân quyền hoặc đối chiếu với nguồn.

**Ranh giới thực hành:** toàn bộ tên, nhóm phụ trách, package, chứng từ và liên kết bên dưới là dữ liệu giả lập. Bài chỉ thiết kế và kiểm tra một inventory trong bộ nhớ; không kết nối SAP, không đổi tên đối tượng thật, không sửa package/InfoArea thật, không tạo transport, không kích hoạt hay triển khai. Một bản inventory đạt kiểm tra không phải bằng chứng SAP đã chấp nhận mô hình hoặc môi trường đã vận hành đúng.

## 2. Tên kỹ thuật không phải nhãn nghiệp vụ

### 2.1. Bốn lớp thông tin cần lưu riêng

| Lớp | Ví dụ giả lập | Dùng để làm gì | Không dùng để kết luận điều gì |
|---|---|---|---|
| Loại đối tượng | `INFOOBJECT`, `ADSO`, `COMPOSITE`, `QUERY` | Phân loại trong sổ đăng ký của bài | Không tự coi các chuỗi này là toàn bộ mã TLOGO SAP |
| Tên kỹ thuật | `ZFSALES` | Nhận diện đối tượng trong phạm vi kỹ thuật đã xác định | Không chứng minh số liệu đúng hoặc tên được SAP chấp nhận |
| Nhãn/mô tả | `Doanh thu thuần theo chứng từ` | Giúp người đọc hiểu mục đích | Không làm khóa nối; nhãn có thể trùng hoặc thay đổi |
| Hợp đồng ngữ nghĩa | Doanh thu thuần, chưa thuế, VND, theo công ty và dòng chứng từ | Xác định ý nghĩa số liệu, grain và đơn vị | Không suy ra chỉ từ chuỗi `SALES` |

SAP hướng dẫn nhập **technical name** và **description** như hai thông tin riêng khi tạo InfoObject hoặc DataStore object. Đây là cơ sở để không gộp định danh với mô tả. Bài không thực hiện các thao tác tạo đó. [SAP: Creating InfoObjects](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/f3722f8bd0e04d3e8f93bd7477c9980d.html), [SAP: Creating DataStore Objects Using the Wizard](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/480806ea194c44a0a8041de0bd0ab537.html).

Hai đối tượng có cùng nhãn “Doanh thu” không mặc nhiên là một đối tượng. Một đối tượng có nhãn tiếng Việt và tiếng Anh vẫn có thể là cùng định danh kỹ thuật. Vì vậy:

- Lưu nhãn theo ngôn ngữ trong hồ sơ mô tả nếu dự án đa ngôn ngữ.
- Không nối inventory, quyền sở hữu hoặc bảng phụ thuộc bằng nhãn.
- Không tự chuyển có dấu thành không dấu rồi coi kết quả là một tên kỹ thuật hợp lệ.
- Không thay thế chuỗi tên trong tài liệu để giả định mọi tham chiếu kỹ thuật đã được cập nhật.

### 2.2. Khóa của sổ đăng ký

Bài chọn khóa nội bộ:

```text
registry_key = scope + "/" + kind + ":" + technicalName
Ví dụ: LAB_CATALOG/ADSO:ZFSALES
```

`scope=LAB_CATALOG` chỉ là nhãn phạm vi của fixture, không phải SID, destination hay kết nối. Trong dự án thực tế, hồ sơ cần xác định rõ hệ thống/phạm vi và metadata định danh do công cụ cung cấp. Hai bản cùng tên ở hai hệ thống không tự động là hai phiên bản đồng nhất về nội dung.

Việc giữ `kind` trong khóa giúp tránh nhầm loại đối tượng khi tìm kiếm hoặc rà soát. Nó **không tuyên bố** SAP cho phép mọi loại đối tượng dùng chung một tên. Quy tắc duy nhất tên thực tế vẫn phải kiểm tra theo loại đối tượng, công cụ và release. Nếu làm việc với BW Search thật ở một bước được phép sau này, cần sử dụng đúng loại TLOGO và tên đối tượng, không suy đoán từ nhãn của inventory.

## 3. Giới hạn SAP và quy ước dự án là hai nguồn khác nhau

### 3.1. Không áp một giới hạn độ dài cho mọi thứ

Tài liệu namespace của SAP NetWeaver BW 7.31 nêu nguyên tắc độ dài tên tối đa khác nhau giữa các loại BW object; namespace khách hàng/đối tác có tiền tố dạng `/XYZ/` cần được chuẩn bị trước khi dùng. Đây là nguồn tham khảo lịch sử về namespace, không phải bảng giới hạn cho mọi đối tượng BW/4HANA hiện tại. Vì thế, không lấy độ dài của một loại đối tượng áp cho package, query, InfoArea hoặc mọi đối tượng khác. [SAP: Namespaces for BW Objects](https://help.sap.com/docs/SAP_NETWEAVER_731_BW_ABAP/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/4a14159c174f0452e10000000a421937.html?version=7.31.28).

Ví dụ có phạm vi rõ ràng: trang tạo DataStore object của **SAP BW/4HANA 2023 SPS00 Modeling User Guide** ghi tên kỹ thuật từ 3 đến 9 ký tự và có lưu ý riêng về độ dài khi dùng namespace. Không mở rộng phát biểu này thành “mọi tên trong BW tối đa 9 ký tự”; cũng không tự diễn giải cách tính tiền tố namespace cho một release khác. Khi áp dụng thật, cần đối chiếu đúng trang tài liệu và kiểm tra của wizard thuộc môi trường đích. [SAP: Creating DataStore Objects Using the Wizard](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/480806ea194c44a0a8041de0bd0ab537.html).

Đối với **package**, SAP công bố quy tắc riêng, trong đó package bắt đầu bằng `Y` hoặc `Z` thuộc nhóm dành cho phát triển đặc thù khách hàng. Đây là quy tắc của package, không phải căn cứ để khẳng định mọi loại BW object bắt buộc bắt đầu bằng `Z`. [SAP: Naming Conventions for Packages](https://help.sap.com/docs/ABAP_PLATFORM_BW4HANA/4a368c163b08418890a406d413933ba7/eac05da6f01011d3964000a0c94260a5.html).

### 3.2. Ghi rõ nguồn của từng quy tắc

Một bảng quản trị tối thiểu cần cột `nguồn/quyền quyết định`:

| Vấn đề | Căn cứ | Cách dùng đúng |
|---|---|---|
| Ký tự, độ dài, namespace của đối tượng | Tài liệu SAP cho đúng loại/release và kiểm tra của công cụ đích | Điều kiện kỹ thuật phải đáp ứng; không thay bằng regex tự đặt |
| Tiền tố `Z`, từ viết tắt, cách phân lớp trong fixture | Quy ước nội bộ được chọn trong bài | Có thể chặt hơn giới hạn kỹ thuật; không gắn nhãn “SAP bắt buộc” |
| Tên nhóm owner, trạng thái vòng đời, mã revision | Mô hình quản trị nội bộ | Không coi là user SAP, quyền truy cập hoặc trạng thái active version |
| Package và người chịu trách nhiệm trong object directory | Metadata hệ thống khi có bằng chứng được phép thu thập | Đối chiếu với sổ đăng ký, không lấy sổ đăng ký làm sự thật duy nhất |
| Một đối tượng được phép ngừng dùng | Quyết định quản trị cùng bằng chứng phụ thuộc và đối chiếu | Không suy ra từ việc tên có chữ `OLD` |

Khi chưa biết quy tắc kỹ thuật của release đang dùng, kết luận phù hợp là **chưa đủ căn cứ xác nhận tên hợp lệ**, không phải tự nới giới hạn cho vừa tên mong muốn.

### 3.3. Quy ước nội bộ của fixture

Các điều sau chỉ áp dụng cho bộ dữ liệu học tập:

1. `technicalName` có 3–9 ký tự, bắt đầu bằng `Z`; phần còn lại gồm chữ hoa, số hoặc `_`.
2. Chọn từ viết tắt có nghĩa tương đối ổn định: `COCODE` cho mã công ty, `NETAMT` cho giá trị thuần, `SALES` cho bán hàng. Lưu nghĩa đầy đủ trong mô tả; không yêu cầu người mới đoán từ tên.
3. Không đưa tên cá nhân, ngày chạy, trạng thái `FINAL` hay tên hệ thống vào tên kỹ thuật. Những thuộc tính dễ đổi được lưu thành metadata.
4. Loại và lớp đối tượng là các trường riêng. Tên ngắn không phải nơi nhét toàn bộ kiến trúc.
5. `package=ZBW_FIN`, `infoArea=ZFIN`, `revision=r1` là các giá trị giả lập đã chốt cho baseline.
6. `ACTIVE`, `DEPRECATED`, `RETIRED` là **vòng đời quản trị nội bộ**, không phải trạng thái activation, object version A/M/D hay bằng chứng có dữ liệu trong SAP.

Ví dụ `ZSALES_FINAL_2026` không đạt quy ước fixture vì quá dài và chứa thuộc tính dễ lỗi thời. `ZFSALES` đạt quy ước cú pháp nội bộ nhưng vẫn chưa đủ để xác nhận được phép tạo trên một hệ thống SAP cụ thể.

## 4. Tổ chức và trách nhiệm: InfoArea không thay package

### 4.1. Tách cách nhìn nghiệp vụ khỏi hồ sơ kỹ thuật

InfoArea phục vụ tổ chức các đối tượng trong metadata repository và có thể có InfoArea con. Đây là cách phân nhóm để duyệt mô hình. [SAP: InfoArea, BW/4HANA 2023 SPS00](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=40).

Package là một thuộc tính quản lý kỹ thuật khác. Tài liệu Transport Organizer nêu các thông tin như object directory entry, package, original system và người chịu trách nhiệm. Chúng cần được kiểm chứng riêng, không suy ra từ vị trí của đối tượng trong cây InfoArea. [SAP: Functions of the Transport Organizer Tools](https://help.sap.com/saphelp_em92/helpdata/en/57/38e2a54eb711d182bf0000e829fbfe/content.htm?no_cache=true).

Trong bài, một đối tượng có thể cùng lúc thuộc `infoArea=ZFIN` và `package=ZBW_FIN`. Hai chuỗi không có quan hệ tự động. Hồ sơ phải lưu cả hai vì chúng trả lời những câu hỏi khác nhau:

| Thuộc tính | Câu hỏi quản trị |
|---|---|
| InfoArea | Người mô hình hóa tìm đối tượng trong nhóm nào? |
| Package | Đối tượng được gán vào đơn vị phát triển nào theo metadata đã xác minh? |
| Technical owner | Nhóm nào chịu trách nhiệm sửa và phân tích sự cố kỹ thuật? |
| Business steward | Ai chấp thuận nghĩa của “doanh thu thuần” và quy tắc loại trừ? |
| Người chịu trách nhiệm trong object directory | Metadata SAP hiện ghi nhận ai? Có khớp đầu mối vận hành không? |
| Consumer owner | Ai phải xác nhận đầu ra bị ảnh hưởng nếu thay đổi? |

`owner` trong fixture là nhóm kỹ thuật giả lập, không phải trường SAP được xuất nguyên trạng. Nhóm quản trị cần lập ánh xạ giữa đầu mối nghiệp vụ, kỹ thuật và metadata hệ thống thay vì đồng nhất ba vai trò.

### 4.2. Phân nhóm không phải bằng chứng quyền truy cập

Đặt đối tượng dưới InfoArea `ZFIN` không phải bằng chứng người dùng chỉ đọc được công ty `1000`. Tên package có chữ `FIN` cũng không chứng minh quyền truy cập đã đúng. Bài không thiết kế hoặc thay đổi cơ chế phân quyền; hồ sơ chỉ ghi đường dẫn tới bằng chứng kiểm tra quyền ở một quy trình độc lập khi có yêu cầu.

Tương tự, một đề nghị “sắp xếp lại cho gọn” có thể không chỉ là thay đổi trình bày. SAP nêu việc chuyển đối tượng sang InfoArea khác là thay đổi liên quan transport; tài liệu cũng có chức năng riêng để đổi package assignment. Vì vậy phải phân loại tác động trước, không kéo thả hay sửa package thật như một bước dọn tài liệu. [SAP: Moving InfoAreas and Objects in the InfoArea Hierarchy](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=196), [SAP: Changing Package Assignments](https://help.sap.com/docs/PRODUCT_ID/107a6e8a38b74ede94c833ca3b7b6f51/4a79955bc3df4d27e10000000a42189b.html).

## 5. Hồ sơ vòng đời và tham chiếu

### 5.1. Một dòng inventory cần gì?

Ngoài các trường được kiểm tra bằng code bên dưới, hồ sơ vận hành nên có:

- Mục đích nghiệp vụ, grain, key figure, đơn vị tiền tệ và quy tắc lọc.
- Đầu mối kỹ thuật và người duyệt ngữ nghĩa; không để trống khi người tạo ban đầu rời nhóm.
- Nguồn cung cấp, consumer trực tiếp và consumer bên ngoài được biết.
- Tài liệu đối chiếu nguồn, thời điểm snapshot, phạm vi đã khảo sát và phần chưa xác minh.
- Lịch sử thay đổi: yêu cầu nào, vì sao, thuộc thay đổi nhãn hay thay đổi ngữ nghĩa, người duyệt nào.
- Liên kết bằng chứng kiểm thử và bằng chứng triển khai nếu có ở một công việc được phép khác.
- Đối tượng thay thế, ngày xem xét lại và điều kiện kết thúc nếu đã deprecated.

Không cần nhồi tất cả vào technical name. Metadata có cấu trúc dễ truy vấn và sửa chính xác hơn một tên dài đầy từ viết tắt.

### 5.2. Quy tắc vòng đời của bài

| Trạng thái nội bộ | Ý nghĩa trong inventory | Điều kiện cần trước bước tiếp theo |
|---|---|---|
| `ACTIVE` | Được coi là đang được sử dụng trong phạm vi fixture | Owner, ngữ nghĩa, dependency và bằng chứng đối chiếu còn hiệu lực |
| `DEPRECATED` | Không khuyến nghị phát triển consumer mới; có phương án thay thế được ghi nhận | Xác định consumer còn lại, owner tiếp nhận, kế hoạch đối chiếu và thời hạn xem xét |
| `RETIRED` | Đã kết thúc sử dụng theo phạm vi và bằng chứng đã duyệt | Không có consumer ACTIVE/DEPRECATED nào trong inventory còn tham chiếu; phần ngoài phạm vi phải được xử lý rõ |

Quy tắc “không có consumer tham chiếu” chỉ là một điều kiện quản trị cần thiết, không đủ để cho phép xóa. Cần xét phụ thuộc ngoài inventory, lưu trữ/audit, lịch chạy và chính sách của tổ chức. Bài không xóa đối tượng nào.

`revision=r1` là phiên bản của hồ sơ/hợp đồng giả lập. Nếu hợp đồng ngữ nghĩa thay đổi, người quản trị lập bản đề xuất revision tiếp theo cùng diff và bằng chứng. Không dùng `r1` để đoán trạng thái active của đối tượng SAP.

### 5.3. Chiều của dependency

Bài dùng cạnh:

```mermaid
flowchart LR
  Q["QUERY ZQSALES - FIN_BI"] --> C["COMPOSITE ZCSALES - FIN_DWH"]
  C --> F["ADSO ZFSALES - CURATED"]
  F --> S["ADSO ZSDSTG - RAW"]
  S --> I["INFOOBJECT ZCOCODE - Mã công ty"]
  S --> A["INFOOBJECT ZNETAMT - Giá trị thuần"]
```

Mỗi mũi tên đi từ **consumer sang provider**, không phải chiều tải dữ liệu. Có sáu node và năm cạnh; lần ngược từ `ZFSALES` tìm được `ZCSALES` rồi `ZQSALES` là các consumer chịu tác động.

Hai InfoObject được khai báo là dependency của `ZSDSTG` trong **sổ đăng ký giả lập**. Sơ đồ là phạm vi phụ thuộc được cấp cho bài, không phải định nghĩa BW có thể import hay kích hoạt, và không mô tả mọi transformation, DTP hoặc lịch tải có thể có trong triển khai thật.

Khi cân nhắc thay đổi `ZFSALES`:

- Provider trực tiếp của nó trong fixture là `ZSDSTG`.
- Consumer trực tiếp là `ZCSALES`.
- Consumer gián tiếp là `ZQSALES`.
- Owner của query phải tham gia xác nhận đầu ra, dù query không trỏ trực tiếp tới `ZFSALES`.

SAP cung cấp where-used list và cho phép tìm theo loại TLOGO/tên đối tượng. Phạm vi, object version và các loại đối tượng được duy trì/kích hoạt cho BW Search ảnh hưởng ý nghĩa của một kết quả tìm. Vì vậy, bản ghi “0 kết quả” cần đi kèm phạm vi và điều kiện tìm, không tự biến thành bằng chứng không có bất kỳ consumer nào bên ngoài hệ thống. [SAP: Creating a Where-Used List for SAP BW/4HANA Objects](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/0d2d4d4f723c4fcabe5acfc8384fb5d6.html), [SAP: Searching in the Where-Used List](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/5ae53e6625f7456b8e67d8dced31e35a.html).

## 6. Sản phẩm mẫu: hồ sơ xét đổi nhãn doanh thu

### 6.1. Inventory baseline

Tất cả đối tượng dưới đây có `scope=LAB_CATALOG`, `package=ZBW_FIN`, `infoArea=ZFIN`, `revision=r1`. Mỗi dòng là một bản ghi, không phải câu lệnh tạo đối tượng.

| kind nội bộ | technicalName | label | layer nội bộ | owner giả lập | lifecycle |
|---|---|---|---|---|---|
| `INFOOBJECT` | `ZCOCODE` | Mã công ty | MASTER | FIN_DATA | ACTIVE |
| `INFOOBJECT` | `ZNETAMT` | Giá trị thuần | MASTER | FIN_DATA | ACTIVE |
| `ADSO` | `ZSDSTG` | Chứng từ bán hàng tiếp nhận | RAW | FIN_ETL | ACTIVE |
| `ADSO` | `ZFSALES` | Doanh thu chuẩn hóa | CURATED | FIN_DWH | ACTIVE |
| `COMPOSITE` | `ZCSALES` | Doanh thu báo cáo | CONSUMPTION | FIN_DWH | ACTIVE |
| `QUERY` | `ZQSALES` | Doanh thu theo công ty | CONSUMPTION | FIN_BI | ACTIVE |
| `ADSO` | `ZOLDREV` | Doanh thu lịch sử đã ngừng dùng | ARCHIVE | FIN_DWH | RETIRED |

Các cạnh baseline đúng **5** liên kết như mục 5.3. `ZOLDREV` không có cạnh trong snapshot này. Tên có `OLD` không phải lý do nó được retired; trạng thái ở đây là dữ kiện của fixture.

### 6.2. Hợp đồng số liệu để kiểm tra đổi nhãn

Đầu ra của `ZQSALES` có grain **một dòng mỗi công ty và tiền tệ**. Bài chỉ có VND, không quy đổi tiền, không nhân thêm đơn vị hiển thị. Số âm là điều chỉnh giảm đã được ghi nhận trong nguồn giả lập.

| Công ty | Chứng từ | Dòng | Giá trị thuần VND |
|---|---|---|---:|
| 1000 | D01 | 10 | 120.000.000 |
| 1000 | D01 | 20 | 30.000.000 |
| 2000 | D02 | 10 | 80.000.000 |
| 2000 | D03 | 10 | -10.000.000 |

Khóa dòng nguồn: `(company, document, line)`. Khóa chứng từ trong tình huống này: `(company, document)`. Không bỏ dòng `D01/20` vì nhìn thấy cùng mã chứng từ; đó là dòng hợp lệ thứ hai.

Kết quả kiểm soát độc lập đã tính từ đề:

| Mức kiểm soát | Kỳ vọng |
|---|---:|
| Số dòng nguồn, số khóa dòng duy nhất | 4, 4 |
| Số chứng từ duy nhất | 3 |
| Công ty 1000, VND | 150.000.000 |
| Công ty 2000, VND | 70.000.000 |
| Toàn bộ VND | 220.000.000 |
| Số dòng báo cáo tổng hợp | 2 |

Đổi nhãn “Doanh thu chuẩn hóa” thành “Doanh thu thuần đã chuẩn hóa” phải giữ nguyên khóa kỹ thuật, cạnh và toàn bộ các kiểm soát trên. Nếu đầu ra là `1000=140.000.000`, `2000=80.000.000`, tổng vẫn đúng 220.000.000 nhưng kết quả **sai**. Kiểm tổng một mình không phát hiện chuyển nhầm giá trị giữa công ty.

### 6.3. Các đề nghị cần phân loại

| Đề nghị | Nhận định đúng trước khi thực hiện bất kỳ thay đổi thật nào |
|---|---|
| Chỉnh label của `ZFSALES`, không đổi ý nghĩa | Đề nghị đổi mô tả; kiểm diff khóa/cạnh và đối chiếu số liệu không đổi |
| Đổi `ZFSALES` thành `ZFSALE2` trong bảng inventory | Đã đổi định danh ở bản đề xuất; các tham chiếu cũ chưa tự cập nhật, không được gọi là chỉ đổi nhãn |
| Chuyển `ZFSALES` từ ACTIVE sang RETIRED | Bị chặn trong fixture vì `ZCSALES` còn dùng; phải xử lý cả query gián tiếp |
| Đổi package thành `ZBW_TMP` vì cùng là tên bắt đầu bằng Z | Không đạt hợp đồng package của fixture; cú pháp có vẻ hợp lệ không chứng minh gán đúng |
| Giữ tên `ZFSALES` nhưng chuyển từ chưa thuế sang gồm thuế | Thay đổi ngữ nghĩa; nhãn/tên không đổi không làm nó thành thay đổi an toàn |
| Xóa `ZOLDREV` vì không có cạnh trong snapshot | Chưa được phép; phải xác minh phạm vi, chính sách lưu giữ và quyết định quản trị |

### 6.4. Hồ sơ đầu ra hoàn chỉnh và quyết định đầu-cuối

**Bối cảnh:** FIN_DWH đề nghị mô tả rõ hơn doanh thu chuẩn hóa; FIN_BI cần xác nhận báo cáo theo công ty không đổi. Đầu vào là bảy dòng inventory, năm cạnh ở mục 5.3, bốn dòng nguồn và hợp đồng chưa thuế ở mục 6.2. Không có yêu cầu chỉnh công thức, tên kỹ thuật, package hoặc InfoArea.

Sản phẩm bàn giao là **hồ sơ đề xuất**, gồm bản ghi dưới đây, inventory baseline kèm đúng một diff nhãn, bảng đầu ra và tiêu chí chấp nhận. Đây là thiết kế học tập, không phải request đã được ai phê duyệt trong SAP.

| Trường hồ sơ | Giá trị được chốt trong đề xuất |
|---|---|
| Phạm vi/định danh | `LAB_CATALOG/ADSO:ZFSALES` |
| Phân loại | Chỉ thay label, không đổi ngữ nghĩa |
| Diff duy nhất | `Doanh thu chuẩn hóa` → `Doanh thu thuần đã chuẩn hóa` |
| Bất biến kỹ thuật | Bảy khóa đối tượng, năm cạnh, package `ZBW_FIN`, InfoArea `ZFIN`, revision `r1`, layer, owner và lifecycle giữ nguyên |
| Bất biến nghiệp vụ | Doanh thu thuần chưa thuế, VND, nguồn ở grain công ty/chứng từ/dòng; đầu ra ở grain công ty/tiền tệ |
| Điểm chịu tác động | Provider `ZSDSTG`, consumer trực tiếp `ZCSALES`, gián tiếp `ZQSALES`; FIN_DWH và FIN_BI cần xét hồ sơ |
| Bằng chứng giả lập | Oracle inventory không lỗi; nguồn đúng bốn khóa dòng, ba chứng từ; kết quả hai công ty như bảng dưới |
| Phần chưa xác minh | Metadata SAP thật, phụ thuộc ngoài snapshot, trạng thái activation, transport và quyền truy cập |
| Kết luận | Đủ bằng chứng giả lập để trình xem xét đổi nhãn; không tuyên bố đã đổi trên hệ thống |

Bảng đầu ra kỳ vọng hoàn chỉnh của báo cáo giả lập:

| company | currency | amount |
|---|---|---:|
| 1000 | VND | 150.000.000 |
| 2000 | VND | 70.000.000 |

Tổng kiểm soát ngoài bảng là 220.000.000 VND, không thêm một dòng “tổng” vào grain hai dòng công ty. Từ bốn dòng nguồn: `120.000.000 + 30.000.000 = 150.000.000` và `80.000.000 − 10.000.000 = 70.000.000`. Ba chứng từ là `1000/D01`, `2000/D02`, `2000/D03`.

**Vì sao chọn thiết kế này?**

1. Khóa gồm scope/loại/tên kỹ thuật giữ ổn định để diff không ghép nhầm hai đối tượng cùng label; label được đổi mà không trở thành khóa nối.
2. Inventory và cạnh được giữ riêng để rà cả trách nhiệm lẫn consumer gián tiếp. Chỉ soi dòng `ZFSALES` sẽ bỏ sót query của FIN_BI.
3. Chuẩn số liệu được khai báo độc lập từ đề, kiểm cả dòng nguồn và công ty, không lấy tổng đầu ra tự sinh làm chuẩn. Hai sai lệch ngược dấu có thể triệt tiêu ở tổng toàn bộ.
4. Hồ sơ ghi rõ phần chưa xác minh và trạng thái đề xuất, tránh dùng kết quả một chương trình trong bộ nhớ để thay thế phê duyệt và bằng chứng vận hành SAP.

**Nhánh ngoại lệ:** nếu người đề nghị muốn `ZFSALE2`, hồ sơ chuyển sang thay đổi định danh; năm cạnh cũ không còn là bằng chứng phù hợp, phải dừng kết luận “chỉ đổi nhãn”. Nếu `ZFSALES` bị đánh RETIRED, chặn do `ZCSALES` còn tham chiếu. Nếu số liệu thành 140/80 triệu VND, trả hồ sơ về điều tra chênh lệch từng công ty; không bỏ kiểm công ty chỉ vì tổng vẫn 220 triệu.

| Mã | Given | When | Then: tiêu chí chấp nhận trong fixture |
|---|---|---|---|
| AC1 | Baseline bảy đối tượng và năm cạnh | Áp dụng đúng diff label nêu trên | Không đổi registry key, cạnh, package, InfoArea, owner, layer, revision, lifecycle |
| AC2 | Bốn dòng nguồn đã chốt | Kiểm lại nguồn sau đề nghị | Đúng bốn khóa dòng với giá trị từng dòng, ba khóa chứng từ; không lặp hoặc mất `D01/20` |
| AC3 | Hợp đồng VND theo công ty | Tổng hợp báo cáo | Đúng hai dòng 150/70 triệu, tổng 220 triệu; mỗi công ty/tiền tệ xuất hiện đúng một lần |
| AC4 | Đề nghị đổi technicalName nhưng giữ cạnh cũ | Kiểm inventory và tham chiếu | Phát hiện khóa thiếu/ngoài manifest và tham chiếu treo; không chấp thuận như đổi label |
| AC5 | Consumer còn hoạt động trong fixture | Provider được đề nghị RETIRED | Phát hiện `RETIRED_DEPENDENCY`; yêu cầu xử lý consumer và phạm vi ngoài snapshot |
| AC6 | Oracle giả lập đạt các kiểm tra | Ghi kết luận hồ sơ | Chỉ kết luận trong fixture; SAP runtime, phân quyền và triển khai vẫn chưa được kiểm chứng |

## 7. Bộ kiểm tra xác định trong bộ nhớ

Đoạn JavaScript sau chỉ dùng mảng/đối tượng tổng hợp. Nó không có URL kết nối, thư viện SAP, lệnh hệ điều hành hay thao tác ghi file. Có thể đọc theo bảng kỳ vọng mà không chạy. Nếu tự chạy ngoại tuyến, dùng môi trường JavaScript hỗ trợ `structuredClone`.

`audit` kiểm hợp đồng **của fixture**; nó không xác nhận quy tắc tên của mọi SAP object. Những tập khóa và cạnh kỳ vọng được khai báo tường minh để không lấy chính inventory cần kiểm làm chuẩn cho nó.

```javascript
const scope = "LAB_CATALOG";
const make = (kind, technicalName, label, layer, owner, lifecycle = "ACTIVE") => ({
  scope, kind, technicalName, label, layer, owner, lifecycle,
  package: "ZBW_FIN", infoArea: "ZFIN", revision: "r1"
});
const inventory = [
  make("INFOOBJECT", "ZCOCODE", "Mã công ty", "MASTER", "FIN_DATA"),
  make("INFOOBJECT", "ZNETAMT", "Giá trị thuần", "MASTER", "FIN_DATA"),
  make("ADSO", "ZSDSTG", "Chứng từ bán hàng tiếp nhận", "RAW", "FIN_ETL"),
  make("ADSO", "ZFSALES", "Doanh thu chuẩn hóa", "CURATED", "FIN_DWH"),
  make("COMPOSITE", "ZCSALES", "Doanh thu báo cáo", "CONSUMPTION", "FIN_DWH"),
  make("QUERY", "ZQSALES", "Doanh thu theo công ty", "CONSUMPTION", "FIN_BI"),
  make("ADSO", "ZOLDREV", "Doanh thu lịch sử đã ngừng dùng", "ARCHIVE", "FIN_DWH", "RETIRED")
];
// Đây là schema tham chiếu của bài, không phải cấu hình BW.
const references = [
  ["ADSO:ZSDSTG", "INFOOBJECT:ZCOCODE"],
  ["ADSO:ZSDSTG", "INFOOBJECT:ZNETAMT"],
  ["ADSO:ZFSALES", "ADSO:ZSDSTG"],
  ["COMPOSITE:ZCSALES", "ADSO:ZFSALES"],
  ["QUERY:ZQSALES", "COMPOSITE:ZCSALES"]
];
const expected = new Map([
  ["INFOOBJECT:ZCOCODE", ["MASTER", "FIN_DATA"]],
  ["INFOOBJECT:ZNETAMT", ["MASTER", "FIN_DATA"]],
  ["ADSO:ZSDSTG", ["RAW", "FIN_ETL"]],
  ["ADSO:ZFSALES", ["CURATED", "FIN_DWH"]],
  ["COMPOSITE:ZCSALES", ["CONSUMPTION", "FIN_DWH"]],
  ["QUERY:ZQSALES", ["CONSUMPTION", "FIN_BI"]],
  ["ADSO:ZOLDREV", ["ARCHIVE", "FIN_DWH"]]
]);
const expectedEdges = new Set([
  "ADSO:ZSDSTG>INFOOBJECT:ZCOCODE",
  "ADSO:ZSDSTG>INFOOBJECT:ZNETAMT",
  "ADSO:ZFSALES>ADSO:ZSDSTG",
  "COMPOSITE:ZCSALES>ADSO:ZFSALES",
  "QUERY:ZQSALES>COMPOSITE:ZCSALES"
]);
const shortKey = o => `${o.kind}:${o.technicalName}`;
const registryKey = o => `${o.scope}/${shortKey(o)}`;
function audit(objects, refs) {
  const errors = new Set();
  const seen = new Set();
  const byKey = new Map();
  for (const o of objects) {
    const k = shortKey(o);
    if (seen.has(registryKey(o))) errors.add("DUPLICATE_KEY");
    seen.add(registryKey(o));
    byKey.set(k, o);
    if (o.scope !== scope) errors.add("SCOPE_MISMATCH");
    if (!/^Z[A-Z0-9_]{2,8}$/.test(o.technicalName)) errors.add("LOCAL_NAME_RULE");
    if (typeof o.label !== "string" || !o.label.trim()) errors.add("EMPTY_LABEL");
    if (o.package !== "ZBW_FIN") errors.add("PACKAGE_MISMATCH");
    if (o.infoArea !== "ZFIN") errors.add("INFOAREA_MISMATCH");
    if (o.revision !== "r1") errors.add("REVISION_MISMATCH");
    if (!["ACTIVE", "DEPRECATED", "RETIRED"].includes(o.lifecycle)) {
      errors.add("UNKNOWN_LIFECYCLE");
    }
    if (!expected.has(k)) errors.add("UNEXPECTED_OBJECT");
    else {
      const [layer, owner] = expected.get(k);
      if (o.layer !== layer) errors.add("LAYER_MISMATCH");
      if (o.owner !== owner) errors.add("OWNER_MISMATCH");
    }
  }
  for (const k of expected.keys()) {
    if (!byKey.has(k)) errors.add("MISSING_OBJECT");
  }
  const edges = new Set();
  const graph = new Map();
  for (const [consumer, provider] of refs) {
    const edge = `${consumer}>${provider}`;
    if (edges.has(edge)) errors.add("DUPLICATE_REFERENCE");
    edges.add(edge);
    if (!expectedEdges.has(edge)) errors.add("UNEXPECTED_REFERENCE");
    const c = byKey.get(consumer), p = byKey.get(provider);
    if (!c || !p) errors.add("DANGLING_REFERENCE");
    if (c && p && c.lifecycle !== "RETIRED" && p.lifecycle === "RETIRED") {
      errors.add("RETIRED_DEPENDENCY");
    }
    if (!graph.has(consumer)) graph.set(consumer, []);
    graph.get(consumer).push(provider);
  }
  for (const edge of expectedEdges) {
    if (!edges.has(edge)) errors.add("MISSING_REFERENCE");
  }
  // Hợp đồng của snapshot là đồ thị không chu trình, không phải luật chung mọi BW object.
  const visiting = new Set(), visited = new Set();
  function walk(k) {
    if (visiting.has(k)) { errors.add("CYCLE"); return; }
    if (visited.has(k)) return;
    visiting.add(k);
    for (const p of graph.get(k) || []) walk(p);
    visiting.delete(k);
    visited.add(k);
  }
  for (const k of byKey.keys()) walk(k);
  return [...errors].sort();
}

const sourceRows = [
  {company: "1000", document: "D01", line: "10", amount: 120000000},
  {company: "1000", document: "D01", line: "20", amount: 30000000},
  {company: "2000", document: "D02", line: "10", amount: 80000000},
  {company: "2000", document: "D03", line: "10", amount: -10000000}
];
function rollup(rows) {
  const totals = new Map();
  for (const r of rows) totals.set(r.company, (totals.get(r.company) || 0) + r.amount);
  return [...totals].sort(([a], [b]) => a.localeCompare(b))
    .map(([company, amount]) => ({company, currency: "VND", amount}));
}
function reconcile(rows, report) {
  const errors = [];
  const lineKeys = new Set(rows.map(r => `${r.company}/${r.document}/${r.line}`));
  const documents = new Set(rows.map(r => `${r.company}/${r.document}`));
  if (rows.length !== 4 || lineKeys.size !== 4 || documents.size !== 3) {
    errors.push("SOURCE_GRAIN_MISMATCH");
  }
  if (rows.reduce((s, r) => s + r.amount, 0) !== 220000000) {
    errors.push("SOURCE_TOTAL_MISMATCH");
  }
  // Hợp đồng từng dòng được chép độc lập từ bảng nguồn, không sinh từ rows.
  const sourceWanted = new Map([
    ["1000/D01/10", 120000000], ["1000/D01/20", 30000000],
    ["2000/D02/10", 80000000], ["2000/D03/10", -10000000]
  ]);
  if (rows.some(r => sourceWanted.get(`${r.company}/${r.document}/${r.line}`) !== r.amount) ||
      [...sourceWanted.keys()].some(k => !lineKeys.has(k))) {
    errors.push("SOURCE_ROW_MISMATCH");
  }
  // Chuẩn độc lập theo đề; không gọi rollup để tạo kết quả kỳ vọng.
  const wanted = {"1000": 150000000, "2000": 70000000};
  const keys = report.map(r => `${r.company}/${r.currency}`);
  if (report.length !== 2 || new Set(keys).size !== 2) errors.push("REPORT_GRAIN_MISMATCH");
  for (const company of Object.keys(wanted)) {
    const matches = report.filter(r => r.company === company && r.currency === "VND");
    if (matches.length !== 1 || matches[0].amount !== wanted[company]) {
      errors.push(`COMPANY_MISMATCH:${company}`);
    }
  }
  if (report.reduce((s, r) => s + r.amount, 0) !== 220000000) {
    errors.push("REPORT_TOTAL_MISMATCH");
  }
  return errors.sort();
}
const check = (condition, name) => {
  if (!condition) throw new Error(`FAIL: ${name}`);
  console.log(`PASS: ${name}`);
};
check(audit(inventory, references).length === 0, "inventory baseline");
check(reconcile(sourceRows, rollup(sourceRows)).length === 0, "source/report baseline");
const change = fn => { const x = structuredClone(inventory); fn(x); return x; };
const find = (x, name) => x.find(o => o.technicalName === name);
const relabel = change(x => { find(x, "ZFSALES").label = "Doanh thu thuần đã chuẩn hóa"; });
check(audit(relabel, references).length === 0, "label-only proposal");
const rename = change(x => { find(x, "ZFSALES").technicalName = "ZFSALE2"; });
check(audit(rename, references).includes("DANGLING_REFERENCE"), "rename without reference plan rejected");
const retired = change(x => { find(x, "ZFSALES").lifecycle = "RETIRED"; });
check(audit(retired, references).includes("RETIRED_DEPENDENCY"), "retired provider rejected");
const duplicate = [...structuredClone(inventory), structuredClone(inventory[0])];
check(audit(duplicate, references).includes("DUPLICATE_KEY"), "duplicate key rejected");
const wrongOwner = change(x => { find(x, "ZQSALES").owner = "FIN_ETL"; });
check(audit(wrongOwner, references).includes("OWNER_MISMATCH"), "owner drift rejected");
const wrongPackage = change(x => { find(x, "ZFSALES").package = "ZBW_TMP"; });
check(audit(wrongPackage, references).includes("PACKAGE_MISMATCH"), "package drift rejected");
const swapped = [
  {company: "1000", currency: "VND", amount: 140000000},
  {company: "2000", currency: "VND", amount: 80000000}
];
const mismatch = reconcile(sourceRows, swapped);
check(mismatch.includes("COMPANY_MISMATCH:1000") &&
      mismatch.includes("COMPANY_MISMATCH:2000") &&
      !mismatch.includes("REPORT_TOTAL_MISMATCH"), "same total does not hide company mismatch");
const duplicateSource = [...sourceRows, {...sourceRows[1]}];
const duplicateErrors = reconcile(duplicateSource, rollup(duplicateSource));
check(duplicateErrors.includes("SOURCE_GRAIN_MISMATCH") &&
      duplicateErrors.includes("SOURCE_TOTAL_MISMATCH"), "duplicate source line rejected");
const shiftedSource = sourceRows.map((r, i) => ({
  ...r, amount: r.amount + (i === 0 ? -10000000 : i === 2 ? 10000000 : 0)
}));
check(reconcile(shiftedSource, rollup(sourceRows)).includes("SOURCE_ROW_MISMATCH"),
      "source redistribution with unchanged grand total rejected");
```

Kết quả kỳ vọng là **11 dòng `PASS`** theo đúng thứ tự các lệnh `check`. Ở ca đổi tên, danh sách lỗi có thể có nhiều mã cùng lúc: thiếu khóa cũ, xuất hiện khóa mới ngoài manifest và tham chiếu treo. Không sửa hàm kiểm để bỏ các lỗi đó; đây chính là bằng chứng đề nghị chưa có kế hoạch định danh và tham chiếu đầy đủ.

Kiểm riêng từng dòng nguồn là cần thiết: nếu chỉ kiểm bốn dòng, ba chứng từ và tổng 220 triệu, chuyển 10 triệu từ dòng công ty 1000 sang dòng công ty 2000 có thể lọt khi báo cáo cũ vẫn được giữ. Ca `shiftedSource` phải trả `SOURCE_ROW_MISMATCH`, kể cả khi tổng không đổi.

### Giới hạn của bộ kiểm

- Ca `label-only proposal` chỉ gán label trong bản sao baseline nên các trường khác không đổi. Bản thân `audit` không thay một phép so sánh diff: nó chấp nhận các giá trị lifecycle đã biết nếu không vi phạm dependency, không buộc lifecycle từng dòng bằng baseline. Phải kiểm diff riêng theo AC1; hàm cũng không đánh giá mô tả có trung thực về nghiệp vụ hay không.
- Các kiểm soát số liệu dùng số nguyên VND nhỏ, không mô phỏng decimal, quy đổi tiền hoặc scaling của SAP.
- Hàm nhận đúng cấu trúc dữ liệu mẫu; đây không phải bộ xác thực schema tổng quát cho tệp không tin cậy. Phê duyệt, độ trung thực nhãn và mọi chuyển trạng thái vòng đời hợp lệ vẫn cần người quản trị xét riêng.
- Đồ thị và manifest là snapshot đóng. Không tìm consumer ngoài snapshot, không xác minh transport target, quyền truy cập hay trạng thái hệ thống.
- Thay `owner` bằng một nhóm sai nhưng vẫn có vẻ hợp lý phải bị phát hiện. Kiểm “không rỗng” chưa đủ chứng minh trách nhiệm đã gán đúng.
- Kiểm graph không xác nhận được mô hình thật có thể kích hoạt, tải dữ liệu hoặc chạy query. Bằng chứng đó thuộc công việc khác với quyền thực thi riêng.

## 8. Quy trình xét đề nghị thay đổi mà chưa đụng hệ thống

### Bước 1: Chốt đối tượng và phạm vi

Ghi rõ registry key, loại metadata thật cần đối chiếu, nhãn hiện tại, đề nghị mới, lý do và snapshot. Nếu yêu cầu chỉ nói “đổi Doanh thu”, phải xác định đúng đối tượng thay vì sửa tất cả dòng có cùng nhãn.

### Bước 2: Phân loại thay đổi

- **Nhãn:** giữ nguyên định danh, loại, hợp đồng ngữ nghĩa và dependency.
- **Định danh kỹ thuật:** cần phân tích khả năng hỗ trợ của đúng loại/release, tham chiếu, consumer và phương án tương thích. Không giả định thao tác rename tồn tại cho mọi object.
- **Ngữ nghĩa:** thay đổi công thức, grain, đơn vị, nguồn hoặc bộ lọc, dù tên không đổi.
- **Tổ chức/trách nhiệm:** thay package, InfoArea hoặc owner; mỗi loại cần bằng chứng và người duyệt riêng.
- **Vòng đời:** cần xét consumer trực tiếp/gián tiếp, phương án thay thế và phần ngoài phạm vi chưa biết.

Một yêu cầu có thể thuộc nhiều nhóm. “Đổi tên cho dễ hiểu và thêm VAT” không phải yêu cầu đổi nhãn đơn thuần.

### Bước 3: Lập diff và danh sách chịu tác động

Đối với `ADSO:ZFSALES`, bản đề xuất phải nêu ít nhất `ADSO:ZSDSTG`, `COMPOSITE:ZCSALES`, `QUERY:ZQSALES`, nhóm FIN_DWH và FIN_BI. Phân biệt provider bị phụ thuộc với consumer chịu ảnh hưởng; không đảo chiều cạnh rồi bỏ sót query.

Nếu bằng chứng tìm phụ thuộc chưa đủ phạm vi, ghi rõ “chưa xác minh”, chưa kết luận không có tác động. Không dùng kết quả tìm theo mô tả để thay cho tìm theo định danh và loại đối tượng.

### Bước 4: Xác định kiểm soát cần giữ hoặc đổi

Với đổi nhãn, phải giữ khóa inventory, cạnh, owner, package và hợp đồng số liệu. Với thay ngữ nghĩa, lập kết quả kỳ vọng mới được người phụ trách nghiệp vụ chấp thuận, đồng thời giải thích chênh lệch so với baseline. Không ép thay đổi ngữ nghĩa phải luôn có tổng cũ.

### Bước 5: Ghi quyết định đề xuất, không giả mạo trạng thái thực thi

Một kết luận hợp lệ trong bài:

```text
Đề nghị: đổi label của LAB_CATALOG/ADSO:ZFSALES.
Giữ nguyên: technicalName, kind, package, InfoArea, owner, revision và 5 cạnh.
Ngữ nghĩa: doanh thu thuần chưa thuế; không thay grain hoặc đơn vị VND.
Bằng chứng giả lập: manifest không lỗi; 4 dòng/3 chứng từ;
1000=150.000.000 VND; 2000=70.000.000 VND; tổng=220.000.000 VND.
Kết luận: phù hợp để xem xét như thay đổi mô tả trong phạm vi fixture.
Trạng thái thực thi SAP: chưa thực hiện, không được suy ra từ kết quả trên.
```

Đây không phải biên bản triển khai và không cho phép đổi đối tượng thật. Khi có công việc thực thi được duyệt riêng, cần giữ bằng chứng sau thay đổi và đối chiếu với đề nghị thay vì chỉ ghi “đã xong”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gộp hai dòng “Doanh thu” bằng label | Nhãn không duy nhất; mất phân biệt query và ADSO, có thể gắn sai owner | Dùng `LAB_CATALOG/QUERY:ZQSALES` và `LAB_CATALOG/ADSO:ZFSALES` làm hai khóa riêng |
| Gắn regex `Z...` của bài nhãn “luật SAP” | Kiểm nội bộ bị nhầm với giới hạn đúng loại/release và namespace | Ghi nguồn cho từng quy tắc; tra trang SAP của object/release trước khi xác nhận khả năng tạo |
| Sửa `ZFSALES` thành `ZFSALE2` trong inventory rồi báo xong | Consumer vẫn tham chiếu khóa cũ; sửa tài liệu không cập nhật mô hình | Phân loại là thay định danh, lập diff khóa và đầy đủ provider/consumer; giữ trạng thái đề xuất |
| Đổi package vì cùng tiền tố Z hoặc coi InfoArea chính là package | Cú pháp đúng nhưng sai đơn vị phát triển; vị trí cây không xác định package | Kiểm hai trường riêng với baseline `ZFIN` và `ZBW_FIN`, yêu cầu bằng chứng metadata riêng |
| Chấp nhận 140/80 triệu vì tổng vẫn 220 triệu | Chênh lệch −10/+10 triệu theo công ty bị triệt tiêu | Kiểm khóa báo cáo, từng công ty, đơn vị và tổng; giữ kết quả FAIL dù tổng đạt |
| Chỉ đếm dòng và tổng nguồn, không kiểm khóa/giá trị từng dòng | Chuyển giá trị giữa công ty có thể giữ nguyên tổng nguồn | Dùng manifest bốn khóa dòng/giá trị độc lập; ca `shiftedSource` phải có `SOURCE_ROW_MISMATCH` |
| Xóa `ZOLDREV` hoặc retire `ZFSALES` dựa vào tên/ảnh chụp cục bộ | Bỏ sót consumer đang dùng hoặc nghĩa vụ lưu giữ ngoài snapshot | Chặn provider còn consumer; ghi phạm vi where-used và phần chưa biết, không suy ra quyền xóa từ “0 cạnh” |
| Dùng owner/lifecycle trong inventory làm bằng chứng quyền và activation | Vai trò quản trị bị đánh đồng với user, object version hoặc cấu hình SAP | Lưu bằng chứng vận hành riêng khi được yêu cầu; hồ sơ hiện chỉ xác nhận fixture, không nhận đã chạy SAP |

## Bài thực hành

Các bài độc lập, chỉ xử lý hồ sơ và mảng giả lập. Bài 1–2 là phân loại cơ bản; bài 3–5 xét tác động/ngoại lệ; bài 6–8 tổng hợp bằng chứng và ranh giới kết luận. Không thực hiện thay đổi trên SAP.

1. **Tách định danh.** Đầu vào gồm hai bản ghi cùng label “Doanh thu”: `LAB_CATALOG/QUERY:ZQSALES` và `LAB_CATALOG/ADSO:ZFSALES`. Đầu ra: giữ hay gộp, hai khóa cần lưu và một loại bằng chứng cần tra để biết quan hệ giữa chúng.
2. **Phân loại quy tắc.** Đầu vào là phát biểu “Tất cả object BW phải bắt đầu bằng Z và dài tối đa 9 ký tự” cùng quy ước fixture mục 3.3. Đầu ra: một câu bác bỏ phạm vi sai và danh sách điều kiện cần xác minh trước khi xác nhận tên thật hợp lệ.
3. **Lập tác động đổi định danh.** Đầu vào là inventory bảy dòng và năm cạnh ở mục 5–6; chỉ đổi `ZFSALES` thành `ZFSALE2`. Đầu ra: ít nhất một cạnh treo, một consumer gián tiếp, và lý do chưa thể gọi đề nghị này là đổi label.
4. **Xét vòng đời.** Đầu vào là hai đề nghị độc lập: retire `ZFSALES`, hoặc xóa `ZOLDREV` không có cạnh trong snapshot. Đầu ra: kết luận cho từng đề nghị và bằng chứng còn thiếu; không cộng hai ca thành một thay đổi.
5. **Bắt sai lệch tổ chức.** Đầu vào giữ nguyên các trường khác nhưng đổi package `ZFSALES` thành `ZBW_TMP`, owner `ZQSALES` thành FIN_ETL. Đầu ra: hai mã lỗi dự kiến và một câu giải thích tại sao kiểm “không rỗng” không đủ.
6. **Đối chiếu theo công ty.** Đầu vào là nguồn bốn dòng ở mục 6.2 và báo cáo `1000=140.000.000`, `2000=80.000.000` VND. Đầu ra: chênh lệch báo cáo trừ chuẩn từng công ty, tổng, và kết luận đạt/không đạt cho đề nghị chỉ đổi nhãn.
7. **Xử lý bản lặp nguồn.** Đầu vào là bốn dòng chuẩn cộng thêm đúng dòng `(1000,D01,20,30.000.000)`. Đầu ra: số dòng/khóa dòng/chứng từ, tổng công ty 1000 và toàn bộ, các kiểm soát không đạt, cùng lý do không khử trùng theo document.
8. **Viết kết luận không vượt bằng chứng.** Đầu vào chỉ có `revision=r1`, lifecycle ACTIVE, label đúng và oracle trong bộ nhớ PASS; không có bằng chứng SAP. Đầu ra: một kết luận tối đa ba câu phân biệt điều đã chứng minh với activation, transport và phân quyền chưa kiểm chứng.

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

1. Không gộp bằng label. Giữ hai khóa `LAB_CATALOG/QUERY:ZQSALES` và `LAB_CATALOG/ADSO:ZFSALES`; tra metadata dependency/where-used để xác định quan hệ provider/consumer. Cùng nhãn không phải cùng định danh hay cùng grain.
2. `Z` và phạm vi 3–9 trong bộ kiểm là hợp đồng nội bộ. SAP có quy tắc theo loại/release và namespace; package có tài liệu riêng. Cần xác nhận đúng loại đối tượng, phiên bản, namespace đã chuẩn bị và kiểm tra của công cụ, không kéo dài một quy tắc ra mọi object.
3. Cạnh `COMPOSITE:ZCSALES -> ADSO:ZFSALES` không còn tìm thấy provider nếu inventory chỉ còn `ADSO:ZFSALE2`. Cạnh xuất phát từ `ADSO:ZFSALES` cũng không còn consumer tương ứng. `QUERY:ZQSALES` là consumer gián tiếp. Chỉnh bảng không tự cập nhật đối tượng hoặc consumer thật.
4. `ZCSALES` chưa retired nhưng còn dùng `ZFSALES`, vi phạm quy tắc fixture. `ZOLDREV` chỉ không có cạnh trong snapshot, chưa có kết luận toàn hệ thống/consumer bên ngoài hay quyết định lưu giữ/xóa.
5. `PACKAGE_MISMATCH` và `OWNER_MISMATCH`. Kiểm cú pháp hoặc “không rỗng” không chứng minh giá trị khớp hợp đồng đúng đối tượng. Trên hệ thống thật còn phải kiểm metadata và thẩm quyền thay đổi riêng.
6. Không đạt cho đề nghị chỉ đổi nhãn: chênh lệch báo cáo trừ chuẩn là −10.000.000 VND ở công ty 1000, +10.000.000 VND ở công ty 2000. Tổng báo cáo vẫn 220.000.000 VND, chênh lệch tổng bằng 0 do hai lỗi triệt tiêu; cần truy nguyên ánh xạ công ty/grain thay vì sửa nhãn để che lỗi.
7. Có 5 dòng nhưng chỉ 4 khóa dòng duy nhất và 3 chứng từ; `SOURCE_GRAIN_MISMATCH` và `SOURCE_TOTAL_MISMATCH` không đạt. Tổng nguồn thành 250.000.000 VND. Nếu tổng hợp trực tiếp, công ty 1000 thành 180.000.000, công ty 2000 giữ 70.000.000, tổng báo cáo cũng thành 250.000.000 VND; `COMPANY_MISMATCH:1000` và `REPORT_TOTAL_MISMATCH` không đạt. Không khử theo document vì D01 có hai dòng hợp lệ khác nhau. Cần xác định bản lặp bằng khóa dòng và nguyên nhân phát sinh, không tùy tiện xóa dữ liệu thật.
8. Không. Đó là metadata quản trị của fixture. Một kết luận phù hợp: “Hồ sơ và bộ kiểm đạt trong phạm vi dữ liệu giả lập. Chưa có bằng chứng activation/object version, transport hoặc phân quyền trên SAP.” Cần bằng chứng riêng cho activation/object version, vận chuyển và phân quyền; bài không thu thập hoặc thay đổi chúng.

</details>

## Câu hỏi tự kiểm tra

1. Nếu tên kỹ thuật vẫn giữ nguyên nhưng công thức chuyển sang gồm VAT, hồ sơ nào phải thay đổi và vì sao nhãn đúng chưa đủ?
2. Lưu layer, owner và ngày xem xét lại thành trường riêng có lợi gì so với đưa tất cả vào technicalName?
3. Bất biến số liệu có còn phù hợp khi nghiệp vụ đã chấp thuận thay đổi ngữ nghĩa không?
4. Vì sao một quy ước nội bộ chặt hơn giới hạn kỹ thuật vẫn không thay được kiểm tra hợp lệ của công cụ đích?
5. Khi đọc đồ thị consumer → provider, cần đi theo hay ngược mũi tên để tìm các đầu ra chịu tác động của một provider?
6. Một bản diff label sạch đã đủ để công bố nhãn mới là mô tả nghiệp vụ trung thực chưa?
7. Khi kết quả where-used chỉ tìm active version và một số loại đối tượng, phải ghi giới hạn gì trong hồ sơ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Cần sửa hợp đồng ngữ nghĩa, revision đề xuất và kết quả kiểm soát được người duyệt nghiệp vụ chấp thuận. Thay công thức là thay ý nghĩa dù định danh không đổi; không thể dùng kết luận chỉ đổi nhãn.
2. Các thuộc tính dễ đổi có thể cập nhật và truy vấn mà không đổi định danh hay đứt tham chiếu. Metadata tách biệt cũng cho biết ai sở hữu tại từng lần rà soát, thay vì suy đoán từ tên đã lỗi thời.
3. Không áp máy móc tổng cũ cho ngữ nghĩa mới. Cần bộ kỳ vọng mới độc lập, diff giải thích chênh lệch và phê duyệt phù hợp; vẫn phải đối chiếu nguồn theo hợp đồng mới.
4. Quy ước chỉ quyết định dự án muốn dùng tên nào trong tập tên cho phép, không xác định được toàn bộ tập tên SAP chấp nhận. Loại đối tượng, namespace, duy nhất tên và release còn cần xác minh riêng.
5. Đi ngược cạnh từ provider để lần ra consumer trực tiếp rồi gián tiếp. Đi xuôi từ `ZFSALES` chỉ tìm nguồn phụ thuộc, sẽ không tìm đủ `ZCSALES` và `ZQSALES` chịu tác động.
6. Chưa. Oracle chỉ kiểm nhãn không rỗng và metadata của fixture; người phụ trách nghiệp vụ phải đối chiếu nội dung nhãn với nghĩa doanh thu, thuế, grain và đơn vị để tránh nhãn gây hiểu sai.
7. Ghi object version, loại đối tượng/phạm vi tìm, điều kiện truy cập và phần ngoài khảo sát chưa xác minh. Không suy ra không còn consumer ở inactive version, ngoài loại đã tìm hoặc ngoài hệ thống chỉ từ danh sách hiện có.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản ghi có scope/loại/tên kỹ thuật, không nối hoặc khử trùng inventory bằng label.
- [ ] Quy tắc tên có nguồn quyết định rõ: SAP đúng loại/release hay quy ước fixture; không gọi regex nội bộ là luật SAP.
- [ ] Package và InfoArea được lưu, đối chiếu riêng; không dùng một trường để suy ra trường còn lại.
- [ ] Owner khớp từng đối tượng theo manifest, không chỉ kiểm khác rỗng.
- [ ] Loại thay đổi được ghi rõ: nhãn, định danh, ngữ nghĩa, tổ chức/trách nhiệm hay vòng đời.
- [ ] Diff chỉ đổi label cho ca mẫu; bảy khóa, năm cạnh và toàn bộ thuộc tính bất biến được giữ nguyên.
- [ ] Danh sách tác động gồm consumer trực tiếp `ZCSALES` và gián tiếp `ZQSALES`, không đảo chiều với provider `ZSDSTG`.
- [ ] Không chấp nhận RETIRED khi consumer chưa retired còn tham chiếu; không cho phép xóa từ “0 cạnh” của snapshot.
- [ ] Bốn khóa dòng và giá trị nguồn khớp manifest độc lập, ba chứng từ; không loại mất dòng hợp lệ `D01/20`.
- [ ] Báo cáo có hai dòng VND: 1000=150 triệu, 2000=70 triệu, tổng 220 triệu; ca 140/80 triệu phải không đạt.
- [ ] Oracle có 11 dòng PASS gồm ca âm đổi tên, owner/package sai, provider retired, nguồn lặp và nguồn chuyển giá trị giữ tổng; không sửa chuẩn để che lỗi.
- [ ] Hồ sơ ghi phần chưa xác minh và trạng thái đề xuất, không nhận đã rename/activate/transport/kiểm quyền hoặc triển khai SAP.

## 9. Tóm tắt áp dụng

Một quy tắc đặt tên tốt không chỉ làm danh sách đẹp hơn. Nó phải giúp người tiếp nhận tìm đúng đối tượng, hiểu đúng vai trò, biết ai chịu trách nhiệm và không làm đứt tham chiếu khi thay đổi.

Giữ ba ranh giới rõ ràng:

- **Định danh khác mô tả:** nhãn để đọc, khóa kỹ thuật để nhận diện trong phạm vi đã xác định.
- **SAP constraint khác convention:** giới hạn của SAP cần căn cứ đúng loại/release; prefix và cấu trúc registry của dự án phải được ghi là quy ước nội bộ.
- **Inventory PASS khác hệ thống PASS:** manifest và đối chiếu giả lập chỉ chứng minh phạm vi fixture. Không suy ra rename, transport, activation hay phân quyền thực tế đã thành công.

Với thay đổi chỉ có nhãn, khóa, dependency và số liệu phải giữ nguyên. Với thay đổi ngữ nghĩa hoặc vòng đời, cần hợp đồng và bằng chứng mới, không chỉ một technical name mới.

## Tài liệu tham khảo

Các trang được dùng để giới hạn phát biểu kỹ thuật; release hiển thị trên từng trang cần được đối chiếu lại khi áp dụng vào môi trường khác. Toàn bộ inventory, quy ước, code, tình huống và số liệu trong bài là thiết kế học tập, không trích từ hệ thống khách hàng.

- [Creating InfoObjects](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/f3722f8bd0e04d3e8f93bd7477c9980d.html): phân biệt technical name/description, phạm vi tạo InfoObject.
- [Creating DataStore Objects Using the Wizard, SAP BW/4HANA 2023 SPS00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/480806ea194c44a0a8041de0bd0ab537.html): ví dụ giới hạn tên theo loại/release, không phải quy tắc chung mọi object.
- [Namespaces for BW Objects, SAP NetWeaver BW 7.31](https://help.sap.com/docs/SAP_NETWEAVER_731_BW_ABAP/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/4a14159c174f0452e10000000a421937.html?version=7.31.28): nguồn lịch sử về namespace và sự khác nhau của giới hạn tên; không áp bảng giới hạn cũ thay cho BW/4HANA đích.
- [Naming Conventions for Packages](https://help.sap.com/docs/ABAP_PLATFORM_BW4HANA/4a368c163b08418890a406d413933ba7/eac05da6f01011d3964000a0c94260a5.html): quy tắc riêng của package.
- [InfoArea, SAP BW/4HANA 2023 SPS00](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=40): tổ chức đối tượng trong metadata repository.
- [Functions of the Transport Organizer Tools](https://help.sap.com/saphelp_em92/helpdata/en/57/38e2a54eb711d182bf0000e829fbfe/content.htm?no_cache=true): object directory, package, original system và người chịu trách nhiệm.
- [Moving InfoAreas and Objects in the InfoArea Hierarchy](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=196): tác động liên quan transport khi chuyển InfoArea.
- [Changing Package Assignments](https://help.sap.com/docs/PRODUCT_ID/107a6e8a38b74ede94c833ca3b7b6f51/4a79955bc3df4d27e10000000a42189b.html): package assignment là thao tác quản lý riêng.
- [Creating a Where-Used List for SAP BW/4HANA Objects](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/0d2d4d4f723c4fcabe5acfc8384fb5d6.html): tìm đối tượng sử dụng một đối tượng khác.
- [Searching in the Where-Used List](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/5ae53e6625f7456b8e67d8dced31e35a.html): tìm theo TLOGO/tên, phạm vi và object version.
