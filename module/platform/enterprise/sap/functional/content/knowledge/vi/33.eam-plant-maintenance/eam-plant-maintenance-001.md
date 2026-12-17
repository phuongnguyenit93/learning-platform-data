# Thiết lập functional location, equipment, work center và BOM phụ tùng cho nghiệp vụ bảo trì

## 1. Mục tiêu và phạm vi

Trong SAP EAM/PM, dữ liệu chủ phải trả lời được bốn câu hỏi: **bảo trì ở đâu, bảo trì vật gì, ai thực hiện và cần phụ tùng nào**. Nếu chỉ tạo đủ mã nhưng các liên kết sai, lệnh bảo trì vẫn có thể chọn nhầm đội thực hiện, đề xuất nhầm phụ tùng hoặc đưa chi phí về sai đối tượng.

Sau bài này, người học có thể:

- Phân biệt vị trí chức năng với thiết bị và chọn nơi lưu lịch sử phù hợp.
- Chuẩn bị liên kết nhà máy, bộ phận lập kế hoạch, work center và dữ liệu CO trước khi tạo đối tượng kỹ thuật.
- Thiết lập vị trí FL-01, thiết bị EQ-01 và BOM phụ tùng trong một môi trường học tập.
- Kiểm tra nguồn kế thừa dữ liệu khi lắp thiết bị vào vị trí.
- Chứng minh dữ liệu chủ dùng được bằng chuỗi tham chiếu từ BT-22 đến PM-22, vật tư, công nội bộ và đối tượng nhận chi phí CC-01.

Đây là nội dung của phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ, đối chiếu dữ liệu chủ với chứng từ và bút toán. Bài tập không yêu cầu thao tác trên hệ thống sản xuất thật.

Tên ứng dụng, trường bắt buộc và khả năng sửa cấu hình khác nhau giữa SAP S/4HANA Cloud Public Edition, Private Edition và bản on-premise. Trước thực hành, ghi rõ phiên bản, giao diện và phạm vi được cấp quyền. Ví dụ, tài liệu SAP Public Edition hướng dẫn tạo đối tượng bằng ứng dụng **Create Technical Object**; không vì thế mặc định mọi hệ thống đều có cùng màn hình. [SAP Learning: Configuring Technical Objects](https://learning.sap.com/courses/sap-s-4hana-cloud-public-edition-asset-management-configuration/configuring-technical-objects_e5b3fad5-7f57-4680-b07f-5e35fb1756c5)

## 2. Mô hình đối tượng: nơi chốn, vật thể, nguồn lực và phụ tùng

### 2.1. Phân biệt bốn đối tượng

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ trong bài | Không nên dùng thay cho |
|---|---|---|---|
| Functional location, vị trí chức năng | Chức năng hoặc vị trí nào cần được bảo trì lâu dài? | FL-01 | Mỗi cá thể thiết bị di chuyển hoặc thay thế được |
| Equipment, thiết bị | Vật thể riêng lẻ nào cần quản lý lịch sử độc lập? | EQ-01 | Toàn bộ cây khu vực hoặc mọi phụ tùng tiêu hao |
| Maintenance work center | Đơn vị nguồn lực nào chịu trách nhiệm hoặc thực hiện công việc? | Đội bảo trì đã được duyệt trong môi trường học | Bản thân thiết bị được sửa hoặc cost center nhận quyết toán |
| Maintenance BOM | Những cụm và phụ tùng bảo trì nào thuộc cấu trúc đối tượng? | Danh sách phụ tùng thích hợp cho EQ-01 | Tồn kho, phiếu xuất hoặc định mức sản xuất V6 |

Equipment là đối tượng vật lý riêng được bảo trì độc lập; bản ghi của nó có thể chứa dữ liệu tổ chức và vị trí phục vụ bảo trì. Vì vậy, thay thiết bị không nên đồng nghĩa với đổi tên thiết bị cũ thành thiết bị mới rồi làm mất ý nghĩa lịch sử. [SAP Help: Equipment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e98c7c41bbe8439e90daa5c114a7573b/c1d5b853dcfcb44ce10000000a174cb4.html)

Mối quan hệ trong nhánh thực hành:

```text
Nhà máy NM01
  └─ Vị trí chức năng FL-01
       └─ Thiết bị EQ-01 được lắp tại vị trí
            ├─ Bộ đếm giờ vận hành
            └─ Cấu trúc phụ tùng bảo trì

Dữ liệu trách nhiệm và nguồn lực
  Work center bảo trì → nguồn lực, công nội bộ, liên kết CO
  BT-22 → PM-22 → vật tư / công / dịch vụ → quyết toán CC-01
```

Sơ đồ trên thể hiện quan hệ nghiệp vụ của bài, không ép NM01 thành một functional location cấp cha. **Plant là đơn vị tổ chức, không tự động là một nút trong cây vị trí.**

### 2.2. Quyết định nơi lưu lịch sử

Đặt câu hỏi trước khi tạo mã:

- Nếu thiết bị được thay bằng một máy khác, vị trí phục vụ dây chuyền có còn tồn tại không? Nếu có, nên giữ vị trí ổn định.
- Có cần theo dõi lần sửa, giờ chạy và các lần di chuyển của từng cá thể không? Nếu có, dùng equipment.
- Phụ tùng chỉ cần quản lý số lượng và giá trị kho, hay còn cần lịch sử riêng từng cá thể? Không biến mọi vật tư thành equipment chỉ vì nó xuất hiện trong BOM.
- Nhiều thiết bị giống cấu tạo có thể dùng chung danh sách phụ tùng không? Nếu có, xem xét BOM dùng chung thay vì sao chép nhiều bản.

Việc lắp hoặc tháo thiết bị thiết lập quan hệ giữa equipment và functional location; cần giữ thông tin thời gian sử dụng tại vị trí. Trong một cây equipment, chỉ thiết bị cấp cao nhất được lắp trực tiếp tại functional location. [SAP Help: Equipment at Functional Locations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2ac7fe29a0c94cdd88fb80c2cb9f7758/fe78bb53707db44ce10000000a174cb4.html)

## 3. Chuẩn bị trước khi tạo dữ liệu chủ

### 3.1. Tách cấu hình, dữ liệu chủ và chứng từ

| Lớp | Ví dụ | Cách kiểm soát |
|---|---|---|
| Cấu hình | Quy tắc mã vị trí, category, khoảng số thiết bị, lựa chọn trường, loại work center, BOM usage | Được duyệt và triển khai theo quy trình thay đổi của dự án |
| Dữ liệu chủ | FL-01, EQ-01, work center, material phụ tùng, BOM, điểm đo | Tạo trong đơn vị tổ chức đúng; có chủ sở hữu dữ liệu |
| Chứng từ nghiệp vụ | Thông báo BT-22, lệnh PM-22, đặt trước, xuất/trả vật tư, xác nhận công | Có tham chiếu, thời điểm, số lượng và người chịu trách nhiệm |
| Báo cáo đối chiếu | Lịch sử lắp đặt, số dư lệnh, dòng chi phí, số đo | Dùng để chứng minh liên kết; không sửa trực tiếp để “khớp số” |

Không tạo cấu hình mới chỉ để bỏ qua một thông báo lỗi chưa hiểu. Trước hết kiểm tra lỗi thuộc quyền truy cập, thiếu dữ liệu tổ chức, ngày hiệu lực hay quy tắc nghiệp vụ.

### 3.2. Xác nhận phạm vi tổ chức

Maintenance plant biểu thị nhà máy có đối tượng cần bảo trì; maintenance planning plant là nơi lập kế hoạch. Hai vai trò có thể ở cùng một plant hoặc theo mô hình lập kế hoạch tập trung. Planner group thuộc phạm vi planning plant; work center bảo trì gắn với plant của nó. [SAP Learning: Explaining Organizational Levels](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/explaining-organizational-levels_c86e3042-d911-40d1-9b0f-8348da6a09ce)

Dùng bảng tiền kiểm sau. Những ô đề bài chưa cấp mã phải lấy từ cấu hình môi trường học, **không coi mã tự nghĩ ra là dữ kiện của NM-06**.

| Hạng mục | Đã biết từ đề | Cần xác nhận trong môi trường học |
|---|---|---|
| Nhà máy nghiệp vụ | NM01 | Mã plant SAP tương ứng và company code |
| Vị trí, thiết bị | FL-01, EQ-01 | Category, quy tắc đánh số và trạng thái sử dụng |
| Tổ chức lập kế hoạch | Chưa cấp mã | Planning plant, planner group đã được duyệt |
| Đội bảo trì | Chưa cấp mã | Main work center, plant của work center |
| Nguồn công nội bộ | 200.000 đồng/giờ | Cost center cung cấp công, activity type, kỳ hiệu lực và đơn vị giờ |
| Phụ tùng | 150.000 đồng/chiếc | Material, plant/kho, đơn vị cơ sở, dữ liệu định giá |
| Đối tượng nhận quyết toán | CC-01 | Hiệu lực cost center và quy tắc quyết toán được phép |
| Bộ đếm thiết bị | Giờ vận hành; mốc 2.000 giờ | Điểm đo, loại bộ đếm và thiết lập kế hoạch bảo dưỡng |

Mã nghiệp vụ EQ-01 có thể phải ánh xạ sang số equipment do SAP tự cấp. Khi đó giữ bảng ánh xạ hoặc trường nhận dạng được dự án cho phép; không cố nhập EQ-01 vào khoảng số chỉ chấp nhận số nội bộ.

### 3.3. Sẵn sàng dữ liệu vật tư

BOM có đúng phụ tùng nhưng material chưa được mở rộng cho plant hoặc thiếu đơn vị tính thì vẫn chưa dùng được cho lệnh. Trước khi chọn linh kiện, xác nhận tối thiểu:

1. Mã vật tư và mô tả đủ phân biệt với vật tư gần giống.
2. Đơn vị cơ sở, đơn vị cấp phát và quy đổi nếu có.
3. Plant và kho được phép cấp vật tư.
4. Trạng thái vật tư, nguồn cung và dữ liệu định giá phù hợp.
5. Yêu cầu batch hoặc serial nếu loại vật tư thực hành có quản lý.
6. Có lượng khả dụng cho nhánh kiểm thử đã được chuẩn bị.

**Bài NM-06 không cho tồn kho đầu kỳ phụ tùng bảo trì.** Không suy ra tồn kho cuối kỳ tuyệt đối từ dữ kiện “xuất 2, trả 1”; chỉ suy ra lượng tiêu hao ròng của PM-22.

## 4. Thiết lập functional location FL-01

### 4.1. Thiết kế nhãn và cây cấu trúc

Chọn tiêu chí ổn định: khu vực, dây chuyền, chức năng hoặc vị trí lắp. Không đưa tên người đang phụ trách vào mã vị trí vì người có thể đổi nhưng vị trí vẫn còn.

Trong cấu hình, structure indicator chi phối edit mask và các cấp trong nhãn functional location. Equipment category có thể dùng khoảng số nội bộ hoặc bên ngoài. Hai cơ chế này cần được quyết định trước khi nhập dữ liệu hàng loạt. [SAP Learning: Configuring Technical Objects](https://learning.sap.com/courses/sap-s-4hana-cloud-public-edition-asset-management-configuration/configuring-technical-objects_e5b3fad5-7f57-4680-b07f-5e35fb1756c5)

Với FL-01:

- Kiểm tra nhãn có phù hợp quy tắc được chọn không.
- Nếu hệ thống có cây vị trí sẵn, chọn đúng superior functional location đã được duyệt.
- Không tự bịa vị trí cha từ tên file hay từ mã plant.
- Nếu không có vị trí cha trong bài học, chỉ tạo FL-01 độc lập khi cấu hình và thiết kế dữ liệu cho phép.
- Kiểm tra điều kiện cho phép lắp equipment tại FL-01.

### 4.2. Nhập dữ liệu và kiểm tra sau lưu

Trong chức năng tạo functional location, chọn loại đối tượng và category phù hợp; nhập mô tả đủ rõ để người lập lệnh chọn đúng vị trí. Sau đó đối chiếu dữ liệu vị trí và tổ chức với bảng đã duyệt.

Không cần điền mọi trường hiện trên màn hình bằng một giá trị tạm. Chỉ điền dữ liệu có cơ sở và các trường bắt buộc theo quy trình của hệ thống. Nếu một trường cần dữ kiện chưa có, ghi nhận đó là điều kiện còn thiếu trước khi chạy bài, không gán đại cho qua bước lưu.

Tập trung kiểm tra:

| Nhóm dữ liệu | Câu hỏi kiểm chứng |
|---|---|
| Nhận dạng | Mã và mô tả có chỉ đúng vị trí FL-01? |
| Cấu trúc | Vị trí cha và cấp cây có đúng thiết kế? |
| Vị trí vật lý | Maintenance plant có đúng nhà máy nghiệp vụ? |
| Lập kế hoạch | Planning plant và planner group có đúng phạm vi? |
| Trách nhiệm | Main work center và plant của nó có khớp cặp khóa? |
| Tài chính | Dữ liệu account assignment có được duyệt và còn hiệu lực? |
| Lắp thiết bị | Vị trí có cho phép lắp equipment theo thiết kế? |

Trường **MainWorkCenterPlant** xác định plant đi cùng main work center; điều kiện **EquipmentInstallationIsAllowed** thể hiện khả năng lắp equipment tại functional location. Không kiểm mã work center tách rời khỏi plant của nó. [SAP Help: Functional Location](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f9ba73d1b8c543c2bd2ba1666271af86/8429a8846102407a9a4489860ae421e8.html)

Sau khi lưu, mở lại bằng chức năng hiển thị và xem cây cấu trúc. Lưu được bản ghi mới chỉ chứng minh hệ thống chấp nhận dữ liệu nhập; chưa chứng minh trách nhiệm bảo trì và hạch toán đã đúng.

## 5. Thiết lập equipment EQ-01 và quan hệ lắp đặt

### 5.1. Tạo bản ghi cá thể

Tạo equipment với category và cách đánh số đã xác nhận. Dùng mô tả, số serial, nhà sản xuất hoặc đặc tính kỹ thuật khi dữ liệu nguồn có cung cấp. Không tự tạo serial cho EQ-01 chỉ để làm bản ghi trông đầy đủ.

Tại dữ liệu tổ chức, kiểm tra các giá trị theo phiếu thiết kế. Một equipment có dữ liệu maintenance plant, main work center và vị trí lắp; những dữ liệu này không đồng nghĩa với nhau. [SAP Help: Equipment](https://help.sap.com/docs/PRODUCT_ID/9a02a02d849d4b38a7320d94a71d2a22/75e9ecd8ebcb4ab582c365beddbb2c76.html)

### 5.2. Lắp EQ-01 vào FL-01

Thực hiện trong môi trường học theo trình tự:

1. Mở EQ-01 và kiểm tra chưa có quan hệ lắp đặt xung đột.
2. Chọn chức năng lắp đặt vào FL-01.
3. Nhập thời điểm hiệu lực có chứng cứ từ hồ sơ. Đề bài chỉ cho EQ-01 đang tại FL-01, không cho ngày lắp ban đầu; không dùng ngày tạo dữ liệu làm ngày lắp lịch sử một cách mặc định.
4. Kiểm tra các trường mà hệ thống đề nghị nhận từ vị trí.
5. Lưu, mở lại cả equipment và cây của FL-01.
6. Xác nhận có thể tìm EQ-01 từ FL-01 và tìm vị trí lắp từ EQ-01.

Việc lắp đặt kỹ thuật không thay thế chứng từ kho nếu một quy trình khác còn yêu cầu luân chuyển vật tư hoặc serial. Trong bài này, quan hệ FL-01–EQ-01 là quan hệ cấu trúc, không phải phiếu cấp phụ tùng cho PM-22.

### 5.3. Kiểm nguồn kế thừa, không chỉ kiểm giá trị đang hiện

Một trường trên equipment có thể nhận từ vị trí/cấp equipment phía trên hoặc được duy trì riêng. SAP hỗ trợ xem và lựa chọn nguồn dữ liệu cho các trường liên quan. [SAP Help: Displaying and Changing Data Origin for Equipment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e98c7c41bbe8439e90daa5c114a7573b/7379bb53707db44ce10000000a174cb4.html)

Ví dụ phương pháp kiểm tra:

| Trường cần quan sát | Giá trị đang thấy | Nguồn dữ liệu | Kết luận cần ghi |
|---|---|---|---|
| Maintenance plant | Giá trị đã duyệt | Kế thừa hoặc riêng | Đúng phạm vi NM01 |
| Main work center | Đội đã duyệt | Kế thừa hoặc riêng | Đúng đơn vị chịu trách nhiệm |
| Dữ liệu account assignment | Giá trị đã duyệt | Kế thừa hoặc riêng | Không ghi đè ngoài ý muốn |

Hai bản ghi có cùng giá trị hôm nay vẫn có thể phản ứng khác nhau khi vị trí thay đổi nếu nguồn dữ liệu khác nhau. Trong bản sao kiểm thử, có thể thay một giá trị không nhạy cảm đã được phép ở cấp cha để quan sát; hoàn nguyên sau thử. Không thực hiện phép thử lan truyền trên cây thật.

Khi tháo hoặc chuyển thiết bị sau này, dùng chức năng tương ứng và giữ thời điểm hiệu lực. Không xóa quan hệ cũ rồi sửa văn bản mô tả để thay cho lịch sử lắp đặt.

## 6. Thiết lập work center đúng vai trò

### 6.1. Ba vai trò dễ bị nhầm

| Vai trò | Nơi dùng về mặt nghiệp vụ | Cách hiểu |
|---|---|---|
| Main/responsible maintenance work center | Dữ liệu trách nhiệm, đầu lệnh hoặc đối tượng kỹ thuật | Đội chịu trách nhiệm chính |
| Executing work center | Từng công đoạn của lệnh | Đội hoặc nguồn lực trực tiếp làm công đoạn đó |
| Production work center | Dữ liệu vị trí và tích hợp sản xuất nếu được thiết lập | Nguồn lực sản xuất có thể bị ảnh hưởng bởi bảo trì |

Main work center và executing work center có thể trùng nhau, nhưng không bắt buộc. Ví dụ một đội quản lý lệnh có thể giao một công đoạn cho đội điện; không đổi toàn bộ dữ liệu trách nhiệm chỉ vì một công đoạn khác đội.

Tài liệu SAP phân biệt work center được dùng làm đơn vị chịu trách nhiệm và work center thực hiện ở cấp công đoạn. Work center còn cung cấp công suất cho công việc. [SAP Learning: Explaining Organizational Levels](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/explaining-organizational-levels_c86e3042-d911-40d1-9b0f-8348da6a09ce)

### 6.2. Các bước chuẩn bị nguồn lực

1. Chọn plant và work center category phù hợp với bảo trì.
2. Duy trì mô tả và phạm vi sử dụng, kiểm các giá trị mặc định cho công đoạn.
3. Xác nhận lịch làm việc, khoảng hiệu lực và công suất phù hợp đội thực hiện.
4. Kiểm cách tính lịch và nhu cầu công suất của công đoạn.
5. Kiểm liên kết CO để tính công nội bộ: cost center cung cấp hoạt động, activity type, đơn vị và mức giá đúng kỳ.
6. Mở lại work center và thử dùng nó trong một công đoạn học tập trước khi chấp nhận dữ liệu chủ.

Work center chứa dữ liệu năng lực, lập lịch và tính giá; chi phí công nội bộ liên quan tới activity type trong CO và cost center được liên kết. Các mối liên kết này phải đúng kỳ, không chỉ đúng tên đội. [SAP Learning: Configure Work Centers](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/configure-work-centers_bad63f45-72d9-435a-b112-ed46c393bedc)

**CC-01 trong đề là đối tượng nhận quyết toán PM-22.** Đề không nói CC-01 cũng là cost center cung cấp công của work center. Không tự đồng nhất hai vai trò. Chứng từ phân bổ công nội bộ và chứng từ quyết toán là hai bước khác nhau, không phải hai lần cộng thêm cùng khoản chi phí.

### 6.3. Giờ công không bằng giờ dừng máy

Nhánh NM-06 quy định 1,5 giờ công, trong đó có 30 phút chuẩn bị ngoài khoảng dừng máy. Do đó:

- Xác nhận lao động phải phản ánh đủ 1,5 giờ đã làm.
- Khoảng dừng máy được duyệt là 12:00–13:00 ngày 22/06.
- Không kéo dài thời gian ngừng máy thành 1,5 giờ chỉ vì tổng công nội bộ là 1,5 giờ.
- Không rút công xuống 1 giờ chỉ để làm số giờ giống khoảng dừng.
- Bằng chứng lịch phải cho thấy phần chuẩn bị ngoài giờ dừng không tạo xung đột nguồn lực.

Đề có nguồn lực sản xuất MX-01 trong nhánh lập lịch hữu hạn, nhưng **không khẳng định MX-01 và EQ-01 là cùng một máy**. Muốn kiểm tích hợp PP–PM phải có ánh xạ được duyệt trước. Nếu đã xác nhận quan hệ, còn cần kiểm cấu hình tích hợp và dữ liệu trạng thái dừng của lệnh; gắn một main work center không tự bảo đảm lịch sản xuất bị chặn. [SAP Learning: Configure Work Centers](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/configure-work-centers_bad63f45-72d9-435a-b112-ed46c393bedc)

## 7. Thiết lập BOM phụ tùng

### 7.1. Chọn cách gắn BOM theo nhu cầu

Maintenance BOM mô tả cấu trúc phục vụ bảo trì và hỗ trợ lập kế hoạch phụ tùng, khác với production BOM phục vụ chế tạo sản phẩm. Các loại chính gồm material BOM, equipment BOM và functional location BOM. [SAP Learning: Structuring and Displaying Technical Objects and BOMs](https://learning.sap.com/courses/identifying-business-processes-in-sap-s4hana-service/structuring-and-displaying-technical-objects-and-boms_f1abec46-a4a9-49b3-93dc-8227f05e91dd)

| Cách chọn | Thích hợp khi | Câu hỏi cần kiểm |
|---|---|---|
| Equipment BOM trực tiếp | Cấu trúc riêng của một thiết bị | Đúng EQ-01 và đúng phụ tùng cho cá thể đó? |
| Functional location BOM trực tiếp | Phụ tùng/cụm gắn với vị trí hoặc chức năng | Có nên đi theo vị trí khi đổi thiết bị không? |
| Material BOM dùng chung | Nhiều đối tượng cùng kiểu cấu tạo | Các thiết bị có thực sự cùng cấu tạo và cùng phạm vi thay đổi? |

SAP hỗ trợ gắn BOM trực tiếp với đối tượng hoặc gián tiếp qua material trong trường **Construction type**. Với cách gián tiếp, BOM phụ thuộc material, có thể dùng chung cho nhiều đối tượng cùng kiểu. Khi lập BOM, chọn usage và chỉ báo dòng hỗ trợ nghiệp vụ bảo trì. [SAP Learning: Structuring BOM](https://learning.sap.com/courses/managing-technical-objects-in-sap-s-4hana-asset-management/structuring-bom_c828fe9d-fd31-4762-9a56-ddadca8151ac)

Trong bài, có thể chọn equipment BOM trực tiếp cho EQ-01 để kiểm quan hệ dễ quan sát, nếu môi trường hỗ trợ. Đây là lựa chọn thiết kế cho phép thử, không phải yêu cầu mọi doanh nghiệp phải tạo một BOM riêng cho từng equipment.

### 7.2. Tạo nội dung có thể sử dụng

Thực hiện lần lượt:

1. Chọn đối tượng hoặc material dùng chung theo phương án đã quyết định.
2. Chọn plant, usage, ngày hiệu lực và các điều kiện lựa chọn cần thiết theo hệ thống.
3. Nhập dòng vật tư đúng mã đã xác nhận.
4. Kiểm đơn vị, lượng cấu trúc và loại dòng.
5. Kiểm chỉ báo liên quan bảo trì và trạng thái cho phép sử dụng.
6. Lưu, mở lại đúng ngày tham chiếu, rồi kiểm cấu trúc hiển thị.

Đừng dùng số “xuất 2 chiếc” của PM-22 làm bằng chứng rằng cấu trúc EQ-01 luôn chứa hai chiếc phụ tùng. **Lượng trong cấu trúc, lượng dự kiến thay cho công việc và lượng tiêu hao thực tế có thể khác nhau.** Đề chưa cho định mức lắp trong thiết bị; lượng BOM phải dựa vào thiết kế kỹ thuật được bổ sung, còn lượng yêu cầu của công việc PM-22 là 2 chiếc.

BOM không chứa giá xuất cố định chỉ vì dòng vật tư có giá 150.000 đồng/chiếc trong bài mẫu. Giá thực tế phải đối chiếu với chứng từ và thiết lập định giá của môi trường học.

### 7.3. Kiểm BOM từ góc nhìn lệnh

Đừng dừng ở màn hình hiển thị BOM:

- Tạo hoặc mở lệnh học tập tham chiếu EQ-01.
- Mở cấu trúc/phụ tùng của đối tượng theo chức năng hệ thống hỗ trợ.
- Chọn đúng vật tư vào công đoạn cần dùng.
- Đặt nhu cầu 2 chiếc theo công việc PM-22, không nhân lặp vì vừa chọn từ BOM vừa nhập thủ công.
- Kiểm plant cấp phát, kho và ngày cần.
- Xem đặt trước và nhu cầu còn mở sau các bước xuất/trả.

SAP cho phép lập kế hoạch vật tư theo công đoạn từ BOM của đối tượng hoặc chọn vật tư độc lập. Với vật tư tồn kho, đặt trước và xuất kho là các bước riêng. **Có BOM hoặc có reservation không có nghĩa đã tiêu hao vật tư.** [SAP Learning: Planning Material and Services](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/planning-material-and-services_aef816cb-fcb7-48e6-b9f9-da9247e433af)

BOM bảo trì EQ-01 không phải BOM B1/B2 của sản phẩm V6. Không sao chép thay đổi vòng G1/G2 của MO-06 vào cấu trúc bảo trì khi chưa có chứng cứ kỹ thuật.

## 8. Bài thực hành NM-06: chuẩn bị và kiểm chứng dữ liệu chủ

### 8.1. Dữ kiện của nhánh bảo trì

Dữ liệu giả lập tại nhà máy NM01, tháng 06/2026, giờ Việt Nam; bỏ qua thuế. Nhánh này độc lập với chi phí sản xuất đã chốt.

- Thiết bị EQ-01 đang tại FL-01.
- Mốc bảo dưỡng là 2.000 giờ; số đo trước là 1.995 giờ.
- Số đo 2.001 giờ có thời điểm đo 16:00 ngày 21/06, nhưng được nhập bù vào hệ thống lúc 08:00 ngày 22/06.
- Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995 giờ; lượt kiểm tra lúc 08:15 ngày 22/06 thấy đã đến hạn.
- Bảo trì được bố trí trong khoảng dừng đã duyệt 12:00–13:00 ngày 22/06.
- Từ thông báo BT-22, lệnh PM-22 đặt trước và xuất 2 phụ tùng, giá 150.000 đồng/chiếc; sau đó trả lại 1 chiếc.
- Công nội bộ là 1,5 giờ × 200.000 đồng/giờ, gồm 30 phút chuẩn bị ngoài khoảng dừng máy.
- Dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ.
- Đối tượng nhận quyết toán được duyệt là CC-01. Nếu chi phí dịch vụ đã ghi tại nghiệm thu, hóa đơn khớp không làm tăng chi phí một lần nữa.

Đề chưa cấp mã work center, material phụ tùng, ngày lắp ban đầu hoặc lượng cấu trúc của BOM. Điền các giá trị đã được người quản trị môi trường học cung cấp vào phiếu chuẩn bị. Nếu thiếu, vẫn có thể làm bài thiết kế và đối chiếu giấy; chưa nên tự tạo chứng từ để bù khoảng trống.

### 8.2. Yêu cầu thực hành

**Phần A — Thiết kế**

1. Vẽ quan hệ giữa NM01, FL-01, EQ-01, work center và BOM đã chọn.
2. Giải thích vì sao FL-01 và EQ-01 cần hai bản ghi khác nhau.
3. Chọn cách gắn BOM trực tiếp hoặc gián tiếp, nêu lý do.
4. Tách cost center cung cấp công khỏi đối tượng nhận quyết toán; chỉ dùng CC-01 theo vai trò đã biết.
5. Ghi cách ánh xạ mã đề bài sang mã SAP thực nếu có số nội bộ.

**Phần B — Thiết lập trên bản sao học tập**

1. Xác nhận điều kiện cấu hình và quyền sử dụng.
2. Kiểm work center và dữ liệu CO, rồi tạo hoặc xác minh FL-01, EQ-01.
3. Lắp EQ-01 vào FL-01 bằng thời điểm hiệu lực đã được cung cấp; chụp nguồn dữ liệu các trường trọng yếu.
4. Chuẩn bị material và BOM theo lượng cấu trúc đã được xác nhận.
5. Kiểm có thể chọn đúng phụ tùng từ cấu trúc của EQ-01 vào PM-22 với nhu cầu 2 chiếc.
6. Liên kết bộ đếm giờ với đúng EQ-01; không lẫn với đồng hồ của một thiết bị khác.

**Phần C — Kiểm chứng tích hợp**

1. Mô tả thông tin mà mỗi lượt kiểm tra ngày 21/06 và 22/06 thực sự có thể nhìn thấy.
2. Xác minh BT-22 và PM-22 có đúng reference object, vị trí và đơn vị trách nhiệm.
3. Đối chiếu reservation với phiếu xuất 2 và phiếu trả 1 theo tham chiếu PM-22.
4. Đối chiếu giờ công, mức giá, dịch vụ và đối tượng nhận chi phí.
5. Lập bảng chi phí ròng của PM-22 trước quyết toán.
6. Chứng minh nhánh bảo trì không làm đổi giá thành của MO-06 đã chốt.

Việc đạt mốc giờ không tự bảo đảm hệ thống sẽ sinh lệnh ngay khi nhập số đo. Cần kiểm cấu hình kế hoạch, điều kiện gọi, cách chạy lập lịch và nhật ký kiểm tra của môi trường. Trong bài này, các lượt kiểm tra là mốc quan sát đã cho, không phải lời khẳng định về một cơ chế tự động mặc định của SAP.

### 8.3. Hồ sơ bằng chứng cần lưu

| Bằng chứng | Nội dung tối thiểu |
|---|---|
| Phiếu thiết kế dữ liệu | Phiên bản hệ thống, plant, category, quy tắc mã, work center, material, cách gắn BOM |
| FL-01 | Mã thực, mô tả, plant, cấu trúc, trách nhiệm, điều kiện lắp equipment |
| EQ-01 | Mã thực, liên kết FL-01, thời điểm hiệu lực có căn cứ, nguồn dữ liệu |
| Work center | Cặp khóa plant–work center, nguồn lực, hiệu lực liên kết CO |
| BOM | Đối tượng/material, plant, usage, ngày lựa chọn, dòng phụ tùng và đơn vị |
| Bộ đếm | Đối tượng sở hữu, đơn vị giờ, thời điểm đo và thời điểm nhập |
| BT-22 → PM-22 | Chuỗi tham chiếu và các giá trị được chuyển vào lệnh |
| Vật tư và công | Phiếu xuất/trả, xác nhận công, dòng chi phí tương ứng |
| Dịch vụ và quyết toán | Chứng từ nghiệm thu, hóa đơn nếu có, quy tắc và chứng từ quyết toán |

Không chỉ chụp số tổng. Một số tổng có thể tình cờ đúng dù phiếu xuất thuộc nhầm equipment hoặc công thuộc sai work center.

## 9. Phần tự đối chiếu

Chỉ mở phần này sau khi hoàn thành bài thực hành.

### 9.1. Đối chiếu cấu trúc và thời điểm

Kết quả chấp nhận được phải thể hiện:

- FL-01 là vị trí và EQ-01 là cá thể thiết bị tại vị trí đó.
- Có liên kết lắp đặt có hiệu lực, không chỉ có chữ “FL-01” trong mô tả equipment.
- Work center bảo trì đúng trách nhiệm; công đoạn dùng đúng đội thực hiện.
- BOM cho phép tìm đúng phụ tùng; lượng yêu cầu 2 chiếc được lập một lần trên công việc.
- CC-01 được dùng làm đối tượng nhận quyết toán đã duyệt, không bị suy diễn thành nguồn cung cấp công.

Ba thời điểm của số đo không thể thay thế nhau:

| Thời điểm | Thông tin hoặc hành động |
|---|---|
| Cuối ngày 21/06 | Hệ thống tại lượt kiểm tra chỉ có 1.995 giờ; chưa thấy số đo nhập bù |
| 16:00 ngày 21/06 | Thời điểm thực tế đo 2.001 giờ |
| 08:00 ngày 22/06 | Thời điểm ghi số đo vào hệ thống |
| 08:15 ngày 22/06 | Lượt kiểm tra nhìn thấy 2.001 giờ và xác định đã đến hạn |

Bảng trình bày các mốc theo vai trò, không khẳng định mốc đo diễn ra sau lượt kiểm tra cuối ngày. Điểm cần phân biệt là **thời gian của sự kiện không đồng nghĩa thời gian dữ liệu sẵn có trong hệ thống**. Với 2.001 giờ so với mốc 2.000, thiết bị đã vượt mốc 1 giờ; tại lần đọc trước còn cách mốc 5 giờ.

### 9.2. Đối chiếu lượng và chi phí

| Khoản | Phép tính | Chi phí ròng |
|---|---|---:|
| Phụ tùng | 2 × 150.000 − 1 × 150.000 | 150.000 đồng |
| Công nội bộ | 1,5 × 200.000 | 300.000 đồng |
| Dịch vụ | Một khoản được ghi nhận hợp lệ | 250.000 đồng |
| **Tổng PM-22** | 150.000 + 300.000 + 250.000 | **700.000 đồng** |

Lượng tiêu hao ròng là **1 chiếc**. Nếu hệ thống hiển thị dòng xuất 300.000 và dòng trả giảm 150.000, tổng đúng là 150.000; không chỉ đọc dòng xuất rồi kết luận toàn bộ 300.000 là chi phí cuối cùng.

Các mốc đối chiếu chi phí:

- Sau vật tư ròng và công: 450.000 đồng.
- Sau khi đủ chi phí dịch vụ: 700.000 đồng.
- Khoản dịch vụ được xác nhận sau hoàn tất kỹ thuật phải được đưa vào đối chiếu trước đóng nghiệp vụ. Không kết luận chi phí cuối chỉ từ mốc hoàn tất kỹ thuật.
- Hóa đơn khớp khoản dịch vụ đã ghi nhận không cộng thêm 250.000 vào chi phí lệnh. Nếu thấy tổng 950.000, truy tìm khoản ghi trùng thay vì sửa giá phụ tùng cho cân.
- Theo nhánh bài tập, quyết toán đủ 700.000 về CC-01; kiểm số dư lệnh sau quyết toán và dòng nhận chi phí. Quyết toán chuyển chi phí, không tạo một khoản chi phí nghiệp vụ mới để cộng tổng thành 1.400.000.

Đây là phép thử tích hợp cho dữ liệu chủ. Cơ chế tài khoản cụ thể, chứng từ FI/CO và trạng thái cho phép ghi nhận sau hoàn tất kỹ thuật phải theo cấu hình đã được duyệt của môi trường.

**Không cộng 700.000 đồng của PM-22 vào 7.650.000 đồng của MO-06.** MO-06 là nhánh sản xuất riêng đã chốt theo dữ kiện đề; việc sửa máy không mở lại giá thành lệnh sản xuất đó.

## 10. Chẩn đoán lỗi theo tầng dữ liệu

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý trong môi trường học |
|---|---|---|
| Không tạo được FL-01 | Edit mask, category, quyền và khóa trùng | Dùng nhãn hoặc ánh xạ đã duyệt; không sửa cấu hình toàn cục để lách lỗi |
| Không nhập được EQ-01 | Khoảng số nội bộ/bên ngoài | Dùng số SAP cấp và lưu ánh xạ mã đề bài |
| Không lắp được EQ-01 | Điều kiện lắp tại FL-01, quan hệ đang tồn tại, ngày hiệu lực | Kiểm trạng thái và lịch sử trước khi thử lại |
| Sai đội bảo trì sau lắp | Nguồn dữ liệu ở FL-01 và EQ-01 | Sửa ở đúng nguồn theo thiết kế, không ghi đè hàng loạt |
| Không thấy BOM từ lệnh | Reference object, cách gắn, plant, usage, ngày hiệu lực và lựa chọn dòng | Kiểm từng điều kiện; đừng tạo BOM trùng ngay |
| Có BOM nhưng không có vật tư khả dụng | Material/plant/kho, đơn vị, lượng khả dụng | Tách vấn đề dữ liệu cấu trúc khỏi vấn đề tồn kho |
| Có reservation nhưng chưa có chi phí vật tư | Chứng từ goods issue thực tế | Không ghi chi phí chỉ từ nhu cầu dự kiến |
| Công 1,5 giờ cho chi phí khác 300.000 | Đơn vị, activity type, nguồn cost center, giá và kỳ | Sửa nguyên nhân hoặc giải thích khác biệt môi trường trước khi ghi lại |
| Sai lịch dừng máy | Quan hệ PP–PM, nguồn lực, điều kiện hệ thống và lịch đã duyệt | Không đồng nhất giờ công với thời gian máy ngừng |
| PM-22 ra 950.000 | Khoản dịch vụ có bị ghi hai lần? | Đối chiếu nghiệm thu–hóa đơn và tham chiếu gốc |
| Đúng tổng nhưng sai CC-01 | Quy tắc quyết toán, hiệu lực và chứng từ nhận | Điều chỉnh đúng quy trình; không chỉ sửa mô tả lệnh |

Khi sửa dữ liệu chủ, mở lại lệnh đang kiểm để xem giá trị thực tế. Không mặc định mọi lệnh đã tạo đều được cập nhật hồi tố theo thay đổi master data. Ghi rõ lệnh nào được tạo trước, lệnh nào tạo sau và cần thao tác cập nhật nào được hệ thống hỗ trợ.

## 11. Tiêu chí hoàn thành bài học

- [ ] Phân biệt được plant, functional location, equipment, work center và cost center.
- [ ] Có thiết kế mã và dữ liệu tổ chức được xác nhận, không tự bịa các mã đề chưa cấp.
- [ ] FL-01 và EQ-01 tra cứu được theo cả hai chiều của quan hệ lắp đặt.
- [ ] Đã kiểm nguồn dữ liệu thay vì chỉ kiểm giá trị hiện tại.
- [ ] Work center có liên kết nguồn lực và CO phù hợp với công việc.
- [ ] BOM đúng đối tượng, phạm vi lựa chọn và phụ tùng; không bị nhầm với BOM sản xuất.
- [ ] Nhu cầu PM-22 là 2 chiếc, xuất 2 và trả 1; không có cấp trùng do chọn BOM.
- [ ] Phân biệt được giờ đo, giờ nhập và giờ kiểm điều kiện bảo dưỡng.
- [ ] Đối chiếu được 1,5 giờ công, 1 giờ dừng máy và tổng chi phí 700.000 đồng.
- [ ] Không cộng trùng dịch vụ, quyết toán hoặc chi phí bảo trì vào nhánh sản xuất độc lập.

**Điểm cốt lõi:** Dữ liệu chủ EAM/PM chỉ thực sự dùng được khi từ đối tượng kỹ thuật có thể truy đúng trách nhiệm, phụ tùng, chứng từ và chi phí. Hoàn thành bước tạo mã là điểm bắt đầu; chuỗi bằng chứng khớp nhau mới là kết quả cần đạt.

