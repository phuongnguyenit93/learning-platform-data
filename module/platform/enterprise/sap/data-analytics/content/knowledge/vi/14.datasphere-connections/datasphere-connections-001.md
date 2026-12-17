# Chọn loại connection tương thích hệ thống nguồn

> **Trọng tâm bài học:** Chọn cả đường lấy dữ liệu từ đúng lớp nguồn SAP, đối tượng và feature tới đích theo vòng đời báo cáo cần. **Nguyên tắc cốt lõi:** Chốt tổ hợp nguồn–release–interface–type–feature–chiều–load mode–space rồi kiểm riêng khóa, số tiền, danh tính và trạng thái thay đổi; kết nối được hoặc tổng khớp chưa đủ chứng minh tương thích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lớp ứng dụng S/4HANA, database HANA và mô hình BW/4HANA để định danh đúng nguồn cần dùng.
2. Đọc ma trận type/feature theo chiều nguồn–đích, load mode, loại space và các điều kiện áp dụng.
3. Lập hồ sơ lựa chọn có trạng thái tài liệu, prerequisite và runtime riêng, chỉ rõ cửa chưa đủ bằng chứng.
4. Tính bộ số S1/S2 cho U_A/U_AB bằng khóa đầy đủ và từng currency; phát hiện mất dòng 0, bù trừ và vượt phạm vi.
5. Kiểm update/delete/insert cùng mốc nguồn để phân biệt trạng thái hiện hành với append hai snapshot.
6. Viết quyết định PoC có điều kiện, gắn owner và tiêu chí nghiệm thu mà không mở rộng quyền hoặc thu thập bí mật.

Một nhóm dự án nói “nguồn là S/4HANA, chọn connection HANA cho nhanh”. Nhóm khác đã mở được một OData service và muốn dùng nó cho nạp delta. Cả hai đề xuất có thể đọc ra vài dòng, nhưng chưa trả lời câu hỏi cần thiết: **đường kết nối đó có hỗ trợ đúng đối tượng, tính năng và cách sử dụng dữ liệu mà báo cáo cần hay không?**

Trong chương **Kết nối Datasphere** của SAP Data Analytics, lựa chọn connection là quyết định về cả đường lấy dữ liệu. Đích học tập là một hồ sơ có thể rà soát: nguồn nào, loại connection nào, feature nào, chiều nguồn–đích nào, đối tượng nào và bằng chứng số liệu nào. Không đánh đồng nhãn sản phẩm, một lần xác thực thành công hay một tổng tiền khớp với sự tương thích hoàn chỉnh.

Bài dùng dữ liệu chứng từ và nhật ký thay đổi hoàn toàn tổng hợp. Mọi tên hệ thống, đối tượng, persona, snapshot, ngưỡng thời gian và quyết định PoC trong ví dụ đều do tình huống quy định. Không có kết nối, tài khoản, mật khẩu, token, tenant hay phép chạy SAP thật trong bài; không yêu cầu tạo connection, đổi quyền, triển khai flow hoặc truy cập một địa chỉ thực.

## 1. Chọn cả đường đọc, không chỉ chọn tên nguồn

### 1.1. Đơn vị của quyết định

Một câu “kết nối được SAP” bỏ trống quá nhiều thông tin. Đơn vị nhỏ nhất đủ để thẩm định là tổ hợp:

`hệ nguồn + release + loại đối tượng + interface + connection type + feature + chiều + load mode + loại space + danh tính + hợp đồng dữ liệu`.

Ví dụ, hai đề xuất cùng đi tới một hệ S/4HANA on-premise nhưng không tương đương:

- Đọc CDS view entity được công bố qua ABAP SQL service để federate bằng remote table.
- Dùng đối tượng nguồn đủ điều kiện cho replication flow, nạp ban đầu rồi tiếp tục các thay đổi vào đích phù hợp.

Một đường hướng tới dữ liệu hiện hành tại thời điểm truy vấn; đường kia tạo trạng thái tại đích và cần kiểm vòng đời nạp. Sự khác biệt không nằm ở việc cột doanh thu có cùng tên hay không.

SAP mô tả connection như đối tượng được duy trì theo space trong [Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91). Do đó, hồ sơ còn phải ghi space sử dụng và người chịu trách nhiệm duy trì, thay vì xem connection là một cấu hình chung tự có hiệu lực ở mọi nơi. Khả năng sử dụng thực tế vẫn theo quyền được giao; bài không suy từ membership ra mọi quyền đọc dữ liệu.

### 1.2. Các cửa phải tách riêng

| Cửa kiểm | Câu hỏi cần trả lời | Bằng chứng chưa đủ nếu đứng một mình |
|---|---|---|
| Phân loại nguồn | Đúng sản phẩm, edition, nơi triển khai và release chưa? | Ảnh logo hoặc tên máy có chữ HANA |
| Tương thích tính năng | Connection hỗ trợ feature, chiều và load mode đang cần không? | Tên loại có trong danh sách chọn |
| Đối tượng nguồn | Đúng interface và đối tượng được phép, đủ điều kiện theo tài liệu không? | Đối tượng tồn tại trong nguồn |
| Sẵn sàng kỹ thuật | Chuẩn bị mạng, xác thực và prerequisite đã được bên có thẩm quyền xác nhận chưa? | Máy cá nhân của người thiết kế truy cập được |
| Dữ liệu và quyền | Tập khóa, số tiền, metadata và phạm vi từng người có đúng hợp đồng không? | Một grand total giống số nguồn |
| Vận hành | Khởi tạo, tiếp tục thay đổi, mốc dữ liệu và xử lý lỗi có bằng chứng không? | Một lượt nạp ban đầu thành công |

Các cửa này không bù điểm cho nhau. Một phương án rớt cửa tính năng không trở thành tương thích vì nhóm đã có sẵn hạ tầng mạng. Một phương án đúng tính năng nhưng chưa rõ release không được ghi “đạt, chỉ chờ kết nối”.

### 1.3. Ba trạng thái hữu ích hơn một cột Có/Không

Trong hồ sơ lựa chọn, dùng ít nhất ba trạng thái có ý nghĩa rõ:

- **Có căn cứ tài liệu:** tổ hợp được mô tả trong tài liệu chính thức, với điều kiện áp dụng đã chép vào hồ sơ.
- **Không phù hợp hợp đồng:** có mâu thuẫn xác định, chẳng hạn chọn feature không được loại connection đó cung cấp.
- **Chưa xác minh:** thiếu release, loại đối tượng, cấu hình có hiệu lực hoặc bằng chứng ở hệ thống mục tiêu.

“Chưa xác minh” không có nghĩa sản phẩm không hỗ trợ. Ngược lại, “có căn cứ tài liệu” cũng không có nghĩa tenant của dự án đã sẵn sàng hoặc đã được nghiệm thu.

## 2. Đọc ma trận connection theo đúng cột

### 2.1. Feature khác với giao thức và khác với thao tác nạp

[Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) là điểm bắt đầu để phân biệt các nhóm chức năng. Khi lập hồ sơ, nên viết cả tên feature bằng tiếng Anh để người rà tra đúng tài liệu, đồng thời giải thích việc nó làm trong tình huống.

| Thành phần | Hiểu trong quyết định | Điều không suy ra tự động |
|---|---|---|
| Remote tables | Đối tượng từ xa được dùng qua đường tính năng tương ứng; có thể liên quan federation hoặc replication theo loại connection | Mọi remote table đều có cùng khả năng delta, cùng độ mới hoặc cùng đường mạng |
| Replication flows | Đường sao chép dữ liệu nguồn tới đích theo các mode được hỗ trợ | Mọi nguồn/đích đều nhận mọi load mode; có nạp ban đầu là có delta |
| Data flows | Đường xử lý và lấy dữ liệu theo feature riêng | Đường mạng hoặc xác thực của remote tables chắc chắn dùng được nguyên trạng |
| Model import | Dùng lại mô hình/ngữ nghĩa theo loại nguồn và object được hỗ trợ | Một bảng đọc qua SQL tự có cùng hierarchy, công thức hay hợp đồng của mô hình |
| API tasks | Feature riêng cho tác vụ API theo loại connection tương ứng | Generic HTTP là bộ thay thế cho mọi đường lấy bảng hoặc CDC |

Bảng trên là khung đọc, không phải toàn bộ ma trận chứng nhận. Tra dòng sản phẩm cụ thể rồi đọc tiếp prerequisite, restrictions và mô tả tính năng của chính dòng ấy.

### 2.2. Loại space là một chiều tương thích

Danh sách [Connection Types Delivered by SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/connection-types-delivered-by-sap-9456242.md) phân biệt standard spaces dùng SAP HANA Database với file spaces. File space có tập connection giới hạn và các connection ở đó chỉ hỗ trợ replication flows. Không lấy một ô “yes” trong cột hỗ trợ file space rồi suy ra remote table hoặc model import cũng dùng được ở file space.

Ví dụ, hồ sơ A cần remote table để federate; hồ sơ B chỉ cần một bản nạp vào local table file. Chúng có thể chọn cùng họ nguồn nhưng khác loại space, đích và feature. Vì vậy, đổi storage type hoặc đổi đích là thay đổi tổ hợp phải rà lại, không phải chi tiết triển khai có thể bỏ qua.

### 2.3. Chiều Source/Target phải đọc độc lập

Một connection xuất hiện ở cột nguồn không có nghĩa nó cũng được dùng làm đích. Tương tự, hỗ trợ replication flow không có nghĩa source và target hỗ trợ cùng mọi kiểu nạp.

Theo [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md), phải đối chiếu cả hai đầu với load type cần dùng. Ba khái niệm cần phân biệt là:

- **Initial Only:** nạp tập dữ liệu ban đầu rồi kết thúc.
- **Initial and Delta:** nạp trạng thái đầu và tiếp tục tiếp nhận thay đổi theo cơ chế hỗ trợ.
- **Delta Only:** không nạp lại trạng thái đã có trước mốc bắt đầu; chỉ lấy các thay đổi tiếp theo theo điều kiện sản phẩm.

Không chọn Delta Only cho một đích rỗng rồi tuyên bố đã có toàn bộ lịch sử. Cũng không nối hai snapshot đầy đủ bằng phép append rồi gọi đó là delta. Load type là hợp đồng vòng đời, không phải nhãn tốc độ.

### 2.4. Ma trận rút gọn để định hướng tra cứu

Các hàng sau là ví dụ phân loại dựa trên tài liệu SAP được tra cứu, không thay thế ma trận đang có hiệu lực cho hệ thống cụ thể.

| Nhu cầu thực sự | Họ connection cần xem trước | Đường cần tra | Cửa chưa được bỏ qua |
|---|---|---|---|
| Lấy dữ liệu ứng dụng từ S/4HANA on-premise | SAP S/4HANA On-Premise | Replication flows hoặc remote tables theo đối tượng và mục đích | Release, object/interface, authentication, prerequisite và loại space |
| Lấy dữ liệu từ S/4HANA Cloud | SAP S/4HANA Cloud | Feature của loại Cloud, không sao chép cấu hình on-premise | Edition, interface công bố, điều kiện nguồn và danh tính được phép |
| Đọc đối tượng database HANA được phê duyệt | SAP HANA | Remote tables, flows hoặc model import khi tài liệu áp dụng | Cloud/on-premise, loại object, storage type và điều kiện riêng từng feature |
| Dùng lại analytic query và mô hình BW/4HANA | SAP BW/4HANA Model Transfer | Model import | Đúng nguồn BW/4HANA, object, ngữ nghĩa và hạ tầng được yêu cầu |
| Đọc OData service được phê duyệt | Generic OData | Remote tables hoặc data flows theo tài liệu loại này | Phiên bản OData, authentication, endpoint và đường mạng cho feature |
| Nguồn khác hoặc object store | Loại chuyên biệt cho nguồn trước | Source/target và feature đúng hàng | Không suy năng lực từ một giao thức chung hoặc ảnh ma trận cũ |

Cách dùng bảng là chọn tài liệu phải đọc tiếp, không dùng nó để tự gắn nhãn “hỗ trợ mọi cấu hình” cho một sản phẩm.

## 3. Xác định lớp nguồn: ứng dụng, database hay mô hình

### 3.1. S/4HANA không chỉ là database HANA bên dưới

Tài liệu [SAP S/4HANA On-Premise Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-s-4hana-on-premise-connections-a49a1e3.md) mô tả nhiều loại nguồn theo từng feature, trong đó có CDS view entity qua ABAP SQL service và các nguồn extraction đủ điều kiện. Tài liệu hiện khuyến nghị ABAP SQL service cho federation khi phù hợp và replication flows cho bài toán replication.

Điều này không cho phép thay đối tượng ứng dụng bằng một bảng database có cùng vài cột. Nếu hợp đồng báo cáo cần trạng thái chứng từ, dấu tiền, phạm vi client và dữ liệu được công bố ở lớp ứng dụng, người chọn connection phải chứng minh đường thay thế bảo toàn những điều ấy. Việc database cho đọc bảng không tự chứng minh bảng đó là giao diện phân tích được chủ dữ liệu chấp nhận.

Một ví dụ sai: báo cáo nguồn chỉ nhận POSTED và giữ chứng từ đảo với dấu âm; một view database khác có cả bản nháp và chỉ đưa giá trị tuyệt đối. Hai đường đều trả DOCUMENT_ID và AMOUNT, nhưng không đo cùng tập giao dịch. Không sửa chênh lệch bằng cách đổi tên cột hoặc thêm một chú thích “lấy từ HANA”.

### 3.2. Cùng họ ABAP vẫn phải đọc release và loại đối tượng

Tài liệu [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md) tách điều kiện theo release, security settings và loại source object. Vì vậy, trong hồ sơ phải có kết quả xác nhận của quản trị viên về hệ nguồn cụ thể; không suy từ “2023” rằng mọi support package, note, object và load mode đều sẵn sàng.

Bài không yêu cầu chạy công cụ kiểm note hoặc thay cấu hình nguồn. Người phân tích chỉ ghi tham chiếu bằng chứng được bên có thẩm quyền cung cấp. Nếu chưa có xác nhận, giữ cửa release/object ở trạng thái chưa xác minh. Đặc biệt, khả năng initial load của một CDS view không đủ để suy delta cho chính view đó.

### 3.3. SAP HANA connection dùng cho bài toán database phù hợp

[SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md) bao gồm nguồn on-premise và cloud, nhưng prerequisite khác theo feature. Tài liệu cũng có model import cho các entity có semantics từ HANA Cloud với điều kiện phiên bản riêng.

Vì vậy, không áp quy tắc cũ “HANA chỉ đọc bảng” cho mọi bản, nhưng cũng không suy mọi calculation view của mọi HANA release đều import được cùng ngữ nghĩa. Ghi rõ database edition/version, object, feature, loại space và đường provisioning. Nếu chỉ cần database view được duyệt, đây có thể là ứng viên đúng; nếu cần hợp đồng ứng dụng S/4HANA khác, phải thẩm định lại lớp nguồn.

### 3.4. SAP BW/4HANA Model Transfer không phải connector SQL tổng quát

[SAP BW/4HANA Model Transfer Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-bw-4hana-model-transfer-connections-1caba95.md) phục vụ nhập analytic queries cùng các đối tượng hỗ trợ như CompositeProviders và InfoObjects. Đây là lý do một yêu cầu tái dùng mô hình BW cần được đánh giá ở mức mô hình, không chỉ đối chiếu tên bảng vật lý.

Nếu nguồn trong phiếu là S/4HANA chứ không phải BW/4HANA, chọn loại Model Transfer chỉ vì có chữ HANA là sai lớp. Ngược lại, nếu yêu cầu là giữ lại mô hình BW đã có, việc lấy các dòng database rồi tự dựng lại số tổng không phải bằng chứng rằng ngữ nghĩa BW đã được dùng lại đúng.

### 3.5. Generic OData: giao diện có thật, năng lực phải đúng feature

[Generic OData Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/generic-odata-connections-5d36f1a.md) mô tả remote tables và data flows, có cấu hình phiên bản V2/V4. Không biến một service trả JSON thành bằng chứng loại connection này cung cấp replication flow Initial and Delta cho hợp đồng đang xét.

Ngay trong một loại connection, prerequisite mạng có thể khác giữa remote tables và data flows. Hồ sơ phải chọn đúng feature trước khi yêu cầu quản trị chuẩn bị hạ tầng. Nếu đường được phép không đáp ứng feature đã chọn, ghi chưa phù hợp hoặc đổi thiết kế có phê duyệt; không đề nghị công khai endpoint, tắt kiểm chứng chỉ hoặc đổi cơ chế bảo vệ để làm thử thành công.

## 4. Chuẩn bị danh tính và đường mạng ở cấp thiết kế

### 4.1. Vẽ đúng vai trò của từng thành phần

[Preparing Connectivity for Connections](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/bffbd58c15784a62af0520f171018ded.html) phân loại các chuẩn bị thường gặp theo loại connection và feature. Trong hồ sơ, chỉ ghi thành phần được tài liệu và kiến trúc đã duyệt yêu cầu; Cloud Connector và Data Provisioning Agent không phải hai tên thay thế cho cùng một cổng mạng.

| Thành phần hồ sơ | Người xác nhận | Cách ghi an toàn | Không được coi là bằng chứng |
|---|---|---|---|
| Vị trí nguồn và đường được duyệt | Chủ hệ nguồn, quản trị kết nối | Mã sơ đồ và mã change/approval | Người thiết kế mở được URL từ laptop |
| Thành phần provisioning phù hợp feature | Quản trị tích hợp | Tên công nghệ, môi trường, trạng thái xác nhận | Có một agent bất kỳ trong mạng |
| Bảo vệ kênh và trust | Nhóm quản trị bảo mật | Cơ chế và tham chiếu xác nhận, không ghi khóa | Bỏ xác thực chứng chỉ để qua lỗi |
| Danh tính đọc nguồn | Chủ dữ liệu và quản trị nguồn | Mã persona/tài khoản tham chiếu đã duyệt, phạm vi | Tên người đang mở Datasphere |
| Quyền sử dụng object/feature trong space | Quản trị Datasphere | Space ID và hồ sơ vai trò hiệu lực | Chỉ có ảnh người dùng đăng nhập |
| Người được đọc bản dữ liệu tại đích | Chủ sản phẩm dữ liệu | Ma trận audience, cột và phạm vi dòng | Dữ liệu nguồn đã đọc được nên ai cũng được xem |

Bảng này không phải lệnh cấu hình firewall, tạo tài khoản hay cấp quyền. Khi thiếu chứng cứ, chuyển đúng người xác nhận thay vì thử thêm đường truy cập hoặc yêu cầu người khác gửi bí mật.

### 4.2. Danh tính đọc nguồn và người xem báo cáo có thể khác nhau

Một pipeline được phép lấy A100/B200 có thể dùng danh tính tích hợp với đúng phạm vi đã duyệt. Người xem báo cáo U_A chỉ được đọc A100 tại sản phẩm đích. Việc pipeline có số AB không tự chứng minh người xem A được bảo vệ đúng; hai lớp cần các phép kiểm độc lập.

Ngược lại, nếu connection nguồn chỉ được phép đọc A100, không thể kết luận thiếu B200 là lỗi mapping sau nạp. Trước hết phải so cùng hợp đồng danh tính nguồn. Không tự chuyển sang tài khoản rộng hơn để có đủ số đối chiếu.

Trong bài, oracle tính kỳ vọng cho U_A/U_AB từ fixture đã công bố. Đây là mô phỏng chính sách, không triển khai phân quyền. Không dùng một hàm filter trong JavaScript làm bằng chứng rằng SAP hoặc SAC đã thực thi quyền dòng.

### 4.3. Phân biệt “đã lưu”, “validate được feature” và “đọc đúng object”

Tên trạng thái cụ thể có thể khác theo release và connection. Dù giao diện dùng cách diễn đạt nào, hồ sơ nên giữ ba bằng chứng riêng:

1. Định nghĩa connection đã được lưu theo cấu hình có hiệu lực nào.
2. Kết quả validation cho đúng feature cần sử dụng, kèm thời điểm và danh tính được phép xem kết quả.
3. Kết quả đọc đúng object và đối chiếu dữ liệu ở phạm vi nhỏ đã được duyệt.

Một feature khác đạt không bù cho feature mục tiêu chưa xác minh. Một kiểm tra kết nối không thay thế thử độ phủ khóa, ý nghĩa amount hay áp dụng update/delete. Không chép một câu “connection valid” không biết feature nào vào biên bản nghiệm thu cả sản phẩm.

## 5. Sản phẩm mẫu: chọn đường cho chứng từ doanh thu CONN-01

### 5.1. Yêu cầu và dữ kiện giả lập

Nhóm kiểm soát cần dữ liệu chứng từ từ nguồn giả lập `ERP_SALES_QA`, được mô tả trong inventory là S/4HANA on-premise release 2023. Yêu cầu CONN-01 gồm:

- Nạp tập ban đầu, sau đó phản ánh thêm mới, thay đổi và xóa theo hợp đồng nguồn được duyệt.
- Đích dự kiến là local table trong standard space `FIN_INBOUND` dùng SAP HANA Database; vẫn phải xác minh cấu hình đích/load mode khi PoC thật.
- Giữ một dòng cho mỗi khóa dòng nguồn. Giữ dấu tiền và mã currency; không quy đổi trong lượt chọn connection này.
- Công ty A100/B200; năm tài chính 2026, kỳ 011, ledger 0L, client 100, trạng thái POSTED.
- Dữ liệu hiện hành phải truy vết được về mốc nguồn đã chấp nhận. Ngưỡng học tập là tuổi nguồn không quá 20 phút tại giờ quan sát.
- Báo cáo U_A chỉ thấy A100; U_AB thấy A100/B200. C300 ngoài cả hai phạm vi.
- Đường ingestion, quyền lưu bản sao và bảo vệ sản phẩm tại đích phải được duyệt riêng. Không đưa tất cả người dùng vào space chứa dữ liệu nguồn.

Inventory trong case chưa chứng minh support package, release/security notes, khả năng delta của object hoặc đường mạng đã sẵn sàng. Tên đối tượng học tập `Z_CONN_DOC_V1` là **mã hợp đồng giả lập**, không phải CDS view chuẩn của SAP và không phải object đã được tạo. Trước PoC thật cần bên nguồn xác nhận đối tượng tương ứng cùng interface, trạng thái công bố/extraction và chế độ thay đổi được hỗ trợ.

### 5.2. Cùng chứng từ nhưng khác cột làm bằng chứng sẽ khác

Hợp đồng `DOC_NET_V1` quy định AMOUNT là tiền giao dịch có dấu, không bao gồm quy đổi; client/ledger/công ty/năm là thành phần định danh. DOCUMENT_ID có thể lặp giữa công ty hoặc năm. Currency và kỳ là thuộc tính cần so, không tự thêm vào khóa để che một lỗi đổi currency hoặc đổi kỳ của cùng dòng.

Khóa dòng trong fixture là:

`SOURCE_ID, CLIENT, LEDGER, COMPANY, FYEAR, DOCUMENT_ID, ITEM_ID`.

Khóa chứng từ bỏ ITEM_ID. RID chỉ là nhãn ngắn R01–R16 để học và đối chiếu, không thay cho khóa nghiệp vụ khi áp dụng thật. Những nguồn có grain khác phải chốt khóa khác theo hợp đồng của chúng; không sao chép công thức khóa của fixture vào mọi CDS view.

### 5.3. Fixture S1 gồm 16 dòng

Tất cả dòng có SOURCE_ID = SYN_S4. Cột AMOUNT ghi theo đơn vị currency; code ở mục 7 chuyển sang số nguyên cent để tính chính xác cho hai loại tiền giả lập trong bài. S1 có SOURCE_AS_OF = `2026-12-17T09:00:00+07:00`.

| RID | CLIENT | LEDGER | COMPANY | FYEAR | PERIOD | STATE | DOCUMENT_ID | ITEM_ID | CURRENCY | AMOUNT |
|---|---|---|---|---:|---|---|---|---|---|---:|
| R01 | 100 | 0L | A100 | 2026 | 011 | POSTED | D100 | 001 | USD | 1000.00 |
| R02 | 100 | 0L | A100 | 2026 | 011 | POSTED | D100 | 002 | USD | 200.00 |
| R03 | 100 | 0L | A100 | 2026 | 011 | POSTED | D101 | 001 | USD | -100.00 |
| R04 | 100 | 0L | A100 | 2026 | 011 | POSTED | D102 | 001 | USD | 0.00 |
| R05 | 100 | 0L | A100 | 2026 | 011 | POSTED | D103 | 001 | EUR | 300.00 |
| R06 | 100 | 0L | A100 | 2026 | 011 | POSTED | D104 | 001 | USD | 100.00 |
| R07 | 100 | 0L | B200 | 2026 | 011 | POSTED | D200 | 001 | USD | 600.00 |
| R08 | 100 | 0L | B200 | 2026 | 011 | POSTED | D201 | 001 | USD | -50.00 |
| R09 | 100 | 0L | B200 | 2026 | 011 | POSTED | D202 | 001 | EUR | 150.00 |
| R10 | 100 | 0L | B200 | 2026 | 011 | POSTED | D203 | 001 | USD | 50.00 |
| R11 | 100 | 0L | C300 | 2026 | 011 | POSTED | D300 | 001 | USD | 900.00 |
| R12 | 100 | 0L | A100 | 2026 | 010 | POSTED | D105 | 001 | USD | 700.00 |
| R13 | 100 | 0L | A100 | 2026 | 011 | DRAFT | D106 | 001 | USD | 400.00 |
| R14 | 100 | 0L | A100 | 2025 | 011 | POSTED | D107 | 001 | USD | 800.00 |
| R15 | 100 | 2L | A100 | 2026 | 011 | POSTED | D108 | 001 | USD | 60.00 |
| R16 | 200 | 0L | A100 | 2026 | 011 | POSTED | D109 | 001 | USD | 90.00 |

Các dòng R11–R16 có mục đích khác nhau. R11 là ranh giới công ty của chính sách hai persona. R12–R16 giúp phát hiện sai bộ lọc nghiệp vụ hoặc phạm vi nguồn; chúng không tự chứng minh hệ thống áp quyền theo kỳ, ledger hay client. Phải đọc đúng nguyên nhân của từng điều kiện loại.

### 5.4. Bộ số kiểm soát S1

| Persona | Các dòng được kỳ vọng | Số dòng | Số chứng từ đầy đủ |
|---|---|---:|---:|
| U_A | R01–R06 | 6 | 5 |
| U_AB | R01–R10 | 10 | 9 |

| Persona | Currency | Số dòng | Số chứng từ | Tổng có dấu | Tổng dương | Tổng âm | Trị tuyệt đối |
|---|---|---:|---:|---:|---:|---:|---:|
| U_A | USD | 5 | 4 | 1200.00 | 1300.00 | -100.00 | 1400.00 |
| U_A | EUR | 1 | 1 | 300.00 | 300.00 | 0.00 | 300.00 |
| U_AB | USD | 8 | 7 | 1800.00 | 1950.00 | -150.00 | 2100.00 |
| U_AB | EUR | 2 | 2 | 450.00 | 450.00 | 0.00 | 450.00 |

Tự tính U_A/USD: `1000 + 200 - 100 + 0 + 100 = 1200`. R01/R02 là hai dòng của cùng D100 nên năm dòng USD chỉ có bốn chứng từ. Không cộng 1200 USD và 300 EUR thành “1500 tiền”; đó là hai đại lượng khác đơn vị.

R04 bằng không vẫn là một khóa và một chứng từ thật trong fixture. Một đường đọc thiếu R04 có tổng tiền không đổi nhưng chỉ còn năm dòng/bốn chứng từ của U_A. Đây là lý do không chọn connection hoặc đánh giá PoC chỉ từ một ô SUM.

## 6. So các ứng viên bằng hợp đồng, không bằng cảm giác

### 6.1. Ma trận quyết định của CONN-01

| Phương án | Đề xuất | Tại sao được xem xét | Quyết định cho đúng hợp đồng hiện tại |
|---|---|---|---|
| A | SAP S/4HANA On-Premise, replication flows, Initial and Delta | Đúng họ nguồn ứng dụng và nhu cầu trạng thái đầu cùng thay đổi | **Ưu tiên thẩm định PoC có điều kiện**, còn phải xác minh release/object/đích/prerequisite/identity và runtime |
| B | SAP S/4HANA On-Premise, remote tables để federation | Phù hợp câu hỏi đọc nguồn hiện hành qua interface được hỗ trợ | Giữ làm phương án cho hợp đồng đọc hiện hành; **chưa đáp ứng một mình yêu cầu bản nạp và vòng đời đích** của CONN-01 |
| C | SAP HANA connection đọc view database khác có vài cột giống | Có thể là đường database hợp lệ trong bài toán khác | **Không nhận làm thay thế tương đương** khi chưa chứng minh đúng object, dấu, scope, semantics và quyền lưu |
| D | Generic OData rồi đặt tên flow là CDC | Có một OData service trả dữ liệu mẫu | **Bác cho feature đề xuất**; tên đặt không tạo replication flow Initial and Delta được loại connection đó hỗ trợ |
| E | SAP BW/4HANA Model Transfer | Muốn “giữ nghĩa SAP” | **Sai lớp nguồn** của case S/4HANA; chỉ thẩm định lại nếu bài toán thực là dùng mô hình BW/4HANA |

Đây không phải xếp hạng mọi connection trên thị trường. A được chọn để đi tiếp vì hợp đồng CONN-01 cần một bản tại đích cùng thay đổi; nếu hợp đồng đổi thành đọc hiện hành không lưu bản sao, tiêu chí cho B cũng thay đổi. C có thể đúng với một database view được phê duyệt riêng, nhưng không phải vì thế mà nó tự thay thế A trong hồ sơ này.

### 6.2. Hồ sơ thẩm định A đã điền ở mức thiết kế

| Trường | Giá trị trong hồ sơ học tập |
|---|---|
| DECISION_ID | CONN-01/A, bản 1 |
| Nguồn | ERP_SALES_QA, inventory mô tả S/4HANA on-premise 2023; release chi tiết còn chờ xác nhận |
| Object/interface | Hợp đồng DOC_NET_V1; đối tượng tương ứng Z_CONN_DOC_V1 chỉ là nhãn mô phỏng, cần owner nguồn xác nhận interface và điều kiện extraction/delta |
| Type/feature/direction | SAP S/4HANA On-Premise / replication flows / nguồn vào Datasphere |
| Load mode/đích | Dự kiến Initial and Delta vào local table standard space FIN_INBOUND; cấu hình đích phải được xác nhận tương thích |
| Dữ liệu | Client 100, ledger 0L, A100/B200, FY2026/011, POSTED, signed transaction amount, không quy đổi |
| Nguồn/đích về quyền | Danh tính ingestion được duyệt riêng; persona U_A/U_AB chỉ là chính sách sản phẩm đích phải kiểm riêng |
| Mạng/xác thực | Tham chiếu thiết kế do quản trị xác nhận; không chứa endpoint thật, secret hoặc lệnh cấu hình |
| Mốc | S1 09:00+07, S2 09:20+07; mỗi lần so chốt một snapshot, không trộn |
| Kết luận hiện tại | Chọn hướng để thẩm định, **chưa triển khai, chưa validate feature, chưa nghiệm thu tenant** |

Ba quyết định cần giải thích được:

1. **Chọn type theo lớp ứng dụng và feature theo vòng đời.** Muốn trạng thái ban đầu cùng thay đổi thì phải thẩm định load mode, không dừng ở “đọc được current rows”. Điều này giải thích vì sao A đi tiếp và vì sao B cần hợp đồng khác.
2. **Giữ hợp đồng object và tiền tệ trước khi tối ưu đường lấy.** R04, số âm, R01/R02 cùng chứng từ và các dòng ngoài scope là bộ chống nhầm ngữ nghĩa. Một đường nhanh hơn nhưng không tái lập được các khóa ấy chưa phù hợp.
3. **Tách nguồn đọc rộng được duyệt khỏi sản phẩm người xem.** Quyền ingestion, quyền lưu bản sao và U_A/U_AB là ba câu hỏi riêng; không nghiệm thu U_A bằng một tài khoản rộng rồi chỉ thêm slicer A100.

### 6.3. Cổng trước PoC thực

| Cổng | Bằng chứng cần có | Trạng thái của bài |
|---|---|---|
| G1 Loại/type/feature | Tài liệu chính thức đúng tổ hợp, điều kiện đã ghi | Có căn cứ cho hướng A, không phải xác nhận runtime |
| G2 Release/object | Owner nguồn xác nhận release/security prerequisites, đúng object/interface và mode | Chưa xác minh hệ nguồn thật |
| G3 Đích và vòng đời | Loại space/table, load mode, key và cơ chế giữ trạng thái tương thích | Thiết kế dự kiến, chưa chạy |
| G4 Mạng/identity | Kiến trúc và danh tính nguồn được duyệt cho feature, bảo vệ kênh | Chưa chuẩn bị hoặc kiểm thử hệ thật trong bài |
| G5 Nội dung/quyền | Khóa, attributes, amount và phạm vi target persona | Oracle fixture kiểm được; runtime chưa chạy |
| G6 Vận hành | Initial, update/delete/insert, retry, mốc nguồn và owner khắc phục | Có ca học tập, chưa có kết quả flow thực |

Không ghi “A đạt 5/6 nên cho chạy” khi cửa còn thiếu liên quan quyền hoặc object. Hồ sơ có thể được chấp nhận làm thiết kế PoC, còn quyền thực thi và nghiệm thu vận hành là quyết định khác.

### 6.4. Gói đầu ra và tiêu chí chấp nhận đầu-cuối

Sản phẩm của case là gói thẩm định CONN-01/A-v1: hợp đồng và fixture ở mục 5, ma trận A–E cùng ba quyết định thiết kế ở mục 6, oracle ở mục 7, bảng trạng thái S1/S2 ở mục 8 và phiếu kết luận đã điền ở mục 9.2. Gói này đủ để giao việc xác minh cho đúng owner, không phải cấu hình connection đã triển khai. Bên rà soát phải giữ phần tài liệu, số kỳ vọng tính được và phần runtime chưa thực hiện thành ba lớp bằng chứng riêng.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| DOC_NET_V1/S1, source scope và chính sách hai persona đã chốt | Tính oracle rồi so từng đầu ra với đúng kỳ vọng riêng | U_A đúng R01–R06, 6 dòng/5 chứng từ, 1200 USD và 300 EUR; U_AB đúng R01–R10, 10/9, 1800 USD và 450 EUR. Mỗi khóa một lần; không gộp currency |
| Ca S2 độc lập với update R02, delete R03 và insert R17 | So tập khóa hai chiều, thuộc tính và amount trước tổng hợp | U_A đúng 6/5, 1420 USD/300 EUR; U_AB đúng 10/9, 2020 USD/450 EUR. R03 vắng, R17 có một lần, R02 bằng 240 USD; row count bằng S1 không thay phép so trạng thái |
| Biến thể độc lập mất R04 hoặc thêm R08/R10 vào U_A | Kiểm độ phủ và phạm vi, không lọc observed trước so | Từ chối cả hai dù net USD vẫn khớp. Giữ khóa thiếu hoặc thừa cùng giới hạn bằng chứng; không đổi quyền hay sửa dữ liệu để tạo kết quả đạt |
| Có căn cứ type/feature cho A nhưng release/object/đích/identity chưa được xác nhận; lúc 09:30 còn thấy S1 | Rà riêng G1–G6 và tính tuổi nguồn của đúng bản xem | Chỉ chấp nhận hướng thẩm định có điều kiện, chưa nghiệm thu tenant; S1 tuổi 30 phút không đạt cửa độ mới 20 phút. S2 tuổi 10 phút chỉ đạt cửa độ mới, không tự đóng các cửa kỹ thuật còn thiếu |

Khi thiếu xác nhận object hoặc danh tính, giữ trạng thái chưa xác minh tại đúng cửa và giao chủ nguồn/quản trị xử lý. Khi quan sát dữ liệu ngoài phạm vi trong lượt được phép, dừng đọc thêm và không phân phối; không thử đường khác để hoàn tất hồ sơ. Mỗi hàng là một ca độc lập, không cộng dồn các biến thể hoặc cộng kết quả của hai persona.

## 7. Oracle độc lập chỉ tính trên fixture

Chương trình JavaScript sau tự chứa, không có network, file I/O, SDK SAP hay thông tin xác thực. Có thể chạy bằng Node hoặc một môi trường JavaScript phù hợp để kiểm phần số học. Nó **không** kiểm tra connection type, feature có hiệu lực, implementation notes, quyền SAP hoặc SLA; những cửa đó vẫn cần bằng chứng riêng.

Mỗi dòng trong bảng S1 được biểu diễn đúng một lần trong `raw`. Amount dùng số nguyên cent; các phép tính trong miền nhỏ này là safe integer. Quy tắc hai chữ số thập phân chỉ là hợp đồng USD/EUR của fixture, không phải quy tắc cho mọi currency SAP.

```javascript
"use strict";
const raw = [
  ["R01","100","0L","A100",2026,"011","POSTED","D100","001","USD",100000],
  ["R02","100","0L","A100",2026,"011","POSTED","D100","002","USD",20000],
  ["R03","100","0L","A100",2026,"011","POSTED","D101","001","USD",-10000],
  ["R04","100","0L","A100",2026,"011","POSTED","D102","001","USD",0],
  ["R05","100","0L","A100",2026,"011","POSTED","D103","001","EUR",30000],
  ["R06","100","0L","A100",2026,"011","POSTED","D104","001","USD",10000],
  ["R07","100","0L","B200",2026,"011","POSTED","D200","001","USD",60000],
  ["R08","100","0L","B200",2026,"011","POSTED","D201","001","USD",-5000],
  ["R09","100","0L","B200",2026,"011","POSTED","D202","001","EUR",15000],
  ["R10","100","0L","B200",2026,"011","POSTED","D203","001","USD",5000],
  ["R11","100","0L","C300",2026,"011","POSTED","D300","001","USD",90000],
  ["R12","100","0L","A100",2026,"010","POSTED","D105","001","USD",70000],
  ["R13","100","0L","A100",2026,"011","DRAFT","D106","001","USD",40000],
  ["R14","100","0L","A100",2025,"011","POSTED","D107","001","USD",80000],
  ["R15","100","2L","A100",2026,"011","POSTED","D108","001","USD",6000],
  ["R16","200","0L","A100",2026,"011","POSTED","D109","001","USD",9000]
];
const S1 = raw.map(([rid,client,ledger,company,year,period,state,doc,item,ccy,cents]) =>
  ({rid,src:"SYN_S4",client,ledger,company,year,period,state,doc,item,ccy,cents}));
const policies = { U_A:["A100"], U_AB:["A100","B200"] };
const scope = (rows, persona) => {
  if (!policies[persona]) throw new Error("UNKNOWN_PERSONA");
  return rows.filter(r => r.src==="SYN_S4" && r.client==="100" && r.ledger==="0L"
    && r.year===2026 && r.period==="011" && r.state==="POSTED"
    && policies[persona].includes(r.company));
};
const keyParts = r => [r.src,r.client,r.ledger,r.company,r.year,r.doc,r.item];
const key = r => JSON.stringify(keyParts(r));
const docKey = r => JSON.stringify(keyParts(r).slice(0,-1));
const attrs = ["period","state","ccy"];
function inspect(rows) {
  const byKey = new Map(), groups = new Map();
  for (const r of rows) {
    if (keyParts(r).some(v => v===null || v===undefined || v===""))
      throw new Error("NULL_OR_EMPTY_KEY");
    if (r.cents!==null && !Number.isSafeInteger(r.cents))
      throw new Error("INVALID_AMOUNT");
    const k=key(r); byKey.set(k,(byKey.get(k)||0)+1);
    if (!groups.has(r.ccy)) groups.set(r.ccy,
      {rows:0,known:0,missing:0,net:0,pos:0,neg:0,abs:0,docs:new Set()});
    const g=groups.get(r.ccy); g.rows++; g.docs.add(docKey(r));
    if (r.cents===null) { g.missing++; continue; }
    g.known++; g.net+=r.cents; g.abs+=Math.abs(r.cents);
    if (r.cents>0) g.pos+=r.cents;
    if (r.cents<0) g.neg+=r.cents;
  }
  const totals=Object.fromEntries([...groups].map(([ccy,g]) => [ccy,
    {...g,docs:g.docs.size,approved:g.missing===0?g.net:null}]));
  return {rows:rows.length,keys:byKey.size,
    docs:new Set(rows.map(docKey)).size,
    duplicateKeys:[...byKey].filter(([,n])=>n>1).map(([k])=>k),totals};
}
function compare(expected, observed) {
  const e=inspect(expected), o=inspect(observed);
  if (e.duplicateKeys.length || o.duplicateKeys.length)
    return {pass:false,state:"DUPLICATE_KEY"};
  const E=new Map(expected.map(r=>[key(r),r]));
  const O=new Map(observed.map(r=>[key(r),r]));
  const missing=[...E.keys()].filter(k=>!O.has(k));
  const extra=[...O.keys()].filter(k=>!E.has(k));
  const changed=[], delta={};
  for (const [k,a] of E) {
    const b=O.get(k); if (!b) continue;
    if (attrs.some(p=>a[p]!==b[p])) { changed.push([a.rid,"ATTRIBUTE"]); continue; }
    if (a.cents===null || b.cents===null) { changed.push([a.rid,"UNKNOWN_AMOUNT"]); continue; }
    const d=b.cents-a.cents;
    if (d!==0) changed.push([a.rid,"AMOUNT"]);
    if (!delta[a.ccy]) delta[a.ccy]={signed:0,absolute:0};
    delta[a.ccy].signed+=d; delta[a.ccy].absolute+=Math.abs(d);
  }
  return {pass:missing.length===0 && extra.length===0 && changed.length===0,
    state:"COMPARED",missing,extra,changed,delta,e,o};
}
const assert=(ok,label)=>{if(!ok) throw new Error(label);};
const A=scope(S1,"U_A"), AB=scope(S1,"U_AB");
const ac=inspect(A), bc=inspect(AB);
assert(ac.rows===6 && ac.docs===5 && ac.totals.USD.net===120000,"A_BASE");
assert(ac.totals.EUR.net===30000 && ac.totals.USD.abs===140000,"A_UNITS");
assert(bc.rows===10 && bc.docs===9 && bc.totals.USD.net===180000,"AB_BASE");
assert(bc.totals.EUR.net===45000 && bc.totals.USD.abs===210000,"AB_UNITS");
assert(compare(A,A).pass,"BASE_MATCH");
const withoutZero=A.filter(r=>r.rid!=="R04");
assert(inspect(withoutZero).totals.USD.net===120000
  && compare(A,withoutZero).missing.length===1,"ZERO_STILL_COUNTS");
const compensated=A.map(r=>({...r,cents:r.cents+(r.rid==="R01"?1000:r.rid==="R02"?-1000:0)}));
const cr=compare(A,compensated);
assert(!cr.pass && cr.delta.USD.signed===0 && cr.delta.USD.absolute===2000,"OFFSET");
const outOfScope=[...A,...AB.filter(r=>["R08","R10"].includes(r.rid))];
assert(inspect(outOfScope).totals.USD.net===120000
  && compare(A,outOfScope).extra.length===2,"SCOPE_NET_ZERO");
assert(compare(A,[...A,A[1]]).state==="DUPLICATE_KEY","DUPLICATE");
const missingAmount=A.map(r=>({...r,cents:r.rid==="R02"?null:r.cents}));
assert(inspect(missingAmount).totals.USD.approved===null
  && !compare(A,missingAmount).pass,"NULL_AMOUNT");
const wrongCurrency=A.map(r=>({...r,ccy:r.rid==="R06"?"EUR":r.ccy}));
assert(compare(A,wrongCurrency).changed.length===1,"WRONG_CURRENCY");
// Nhật ký thay đổi này là mô hình học tập, không phải payload/API SAP.
const newRow={...S1[0],rid:"R17",doc:"D110",item:"001",cents:8000};
const S2=S1.filter(r=>r.rid!=="R03")
  .map(r=>({...r,cents:r.rid==="R02"?24000:r.cents})).concat(newRow);
const A2=scope(S2,"U_A"), AB2=scope(S2,"U_AB");
assert(inspect(A2).rows===6 && inspect(A2).docs===5
  && inspect(A2).totals.USD.net===142000,"A_S2");
assert(inspect(AB2).rows===10 && inspect(AB2).docs===9
  && inspect(AB2).totals.USD.net===202000,"AB_S2");
assert(inspect(A2).totals.EUR.net===30000 && inspect(AB2).totals.EUR.net===45000,"EUR_STABLE");
const appendWrong=[...A,...A2];
assert(inspect(appendWrong).rows===12 && inspect(appendWrong).keys===7
  && inspect(appendWrong).totals.USD.net===262000
  && compare(A2,appendWrong).state==="DUPLICATE_KEY","SNAPSHOT_APPEND");
const noDelete=[...A2,A.find(r=>r.rid==="R03")];
assert(inspect(noDelete).totals.USD.net===132000 && !compare(A2,noDelete).pass,"DELETE_MISSED");
const ageMinutes=(asOf,seen)=>(Date.parse(seen)-Date.parse(asOf))/60000;
const seen="2026-12-17T09:30:00+07:00";
assert(ageMinutes("2026-12-17T09:00:00+07:00",seen)===30,"S1_AGE");
assert(ageMinutes("2026-12-17T09:20:00+07:00",seen)===10,"S2_AGE");
console.log("CONN-01 fixture checks: PASS");
```

Comparator không cộng chênh lệch qua currency và không cố tính delta dòng trên khóa trùng. Với thuộc tính currency khác, nó báo ATTRIBUTE thay vì dùng một phép trừ hai loại tiền. Với amount NULL, nó giữ UNKNOWN_AMOUNT và không gọi tổng phần đã biết là tổng được duyệt.

Hàm `scope` chỉ định nghĩa kỳ vọng mô phỏng. **Không áp cùng hàm lọc này lên observed trước khi so** để bỏ các dòng vượt quyền rồi báo đạt. Trong kiểm thử thật được phép, observed phải phản ánh chính đầu ra đã nhận; nếu phát hiện dữ liệu ngoài phạm vi, dừng đọc thêm và giữ bằng chứng tối thiểu theo quy trình, không tiếp tục xuất đầy đủ dữ liệu để phân tích.

## 8. Kiểm vòng đời thay đổi trước khi nói “có delta”

### 8.1. Nhật ký S1 sang S2 của bài học

S2 là trạng thái thay thế S1 tại SOURCE_AS_OF = `2026-12-17T09:20:00+07:00`. Những dòng ngoài ba thay đổi dưới đây giữ nguyên. Đây là diễn giải nghiệp vụ để kiểm, không phải định dạng event của SAP hay hướng dẫn cấu hình CDC.

| Thao tác giả lập | Khóa theo RID | Trạng thái mới | Câu hỏi cần chứng minh |
|---|---|---|---|
| Thay đổi | R02 | AMOUNT từ 200 thành 240 USD | Đích cập nhật đúng một dòng, không giữ cả giá trị cũ và mới |
| Xóa | R03 | Không còn trong trạng thái S2 | Đích không giữ khoản -100 USD chỉ vì lượt đầu đã có |
| Thêm | R17 | A100/D110/001, cùng scope, 80 USD | Có đúng một dòng mới; các thành phần khóa không bị suy từ amount |

Dữ liệu hiện hành kỳ vọng:

| Snapshot | Persona | Số dòng | Số chứng từ | USD | EUR |
|---|---|---:|---:|---:|---:|
| S1 | U_A | 6 | 5 | 1200.00 | 300.00 |
| S2 | U_A | 6 | 5 | 1420.00 | 300.00 |
| S1 | U_AB | 10 | 9 | 1800.00 | 450.00 |
| S2 | U_AB | 10 | 9 | 2020.00 | 450.00 |

Số dòng và số chứng từ bằng nhau giữa S1/S2 không chứng minh không có thay đổi. R03 ra, R17 vào, R02 đổi giá trị. Muốn nghiệm thu trạng thái phải so tập khóa và giá trị, không chỉ row count.

### 8.2. Các đầu ra sai để tập phân loại

| Biến thể độc lập của U_A tại S2 | Dấu hiệu | Kết luận |
|---|---|---|
| Đích còn nguyên S1 | 1200 USD/300 EUR, còn R03 và thiếu R17 | Chưa phản ánh S2; chưa đủ căn cứ quy lỗi cho connection hay object |
| Áp update/insert nhưng quên delete R03 | 7 dòng, USD 1320, EUR 300 | Còn khóa cũ và khoản âm, sai trạng thái hiện hành |
| Append toàn bộ A2 vào A1 | 12 dòng, 7 khóa khác nhau, USD 2620 và EUR 600 | Trộn snapshot, có khóa lặp; không gọi đây là nạp delta |
| Có đủ khóa S2 nhưng R02 vẫn 200 | USD 1380, EUR 300 | Thiếu cập nhật giá trị, không sửa bằng cách chỉ thêm R17 lần nữa |
| Đích S2 đúng số nhưng persona U_A thêm R08/R10 | USD vẫn 1420, thừa hai khóa B200 bù tiền về 0 | Sai phạm vi dù net khớp; dừng nghiệm thu quyền |

Các ca là quan sát giả lập dựng sẵn. Chúng không yêu cầu gây lỗi trên nguồn thật. Khi có sự cố thật, trước hết ghi checkpoint, RUN_ID, trạng thái job và đầu ra được phép quan sát; chưa rõ job còn hoạt động thì không tự chạy chồng hoặc reset đích.

### 8.3. Độ mới cần mốc nguồn của đúng bản đang xem

Tại giờ quan sát 09:30+07:

- Bản S1 có tuổi nguồn 30 phút, không đạt ngưỡng học tập 20 phút cho báo cáo hiện hành.
- Bản S2 có tuổi nguồn 10 phút, đạt riêng cửa độ mới của fixture.
- Một job vừa kết thúc 09:29 nhưng vẫn trả S1 không biến tuổi nguồn thành 1 phút.
- Nếu không có SOURCE_AS_OF đáng tin cho bản đang xem, trạng thái độ mới là chưa biết, không lấy ngày chứng từ làm thay thế.

Ngưỡng 20 phút không phải SLA của SAP. Fixture nhỏ cũng không cho phép suy độ trễ sản xuất hoặc chịu tải. Cần một kế hoạch đo ở môi trường được phép với tải, lịch, phạm vi và ranh giới thời gian đã chốt; đó là cửa khác với tương thích tính năng.

## 9. Quy trình ra quyết định có thể bàn giao

### 9.1. Từ yêu cầu tới một ứng viên có điều kiện

Đi theo thứ tự sau để tránh tốn công chuẩn bị đường sai:

1. Ghi sản phẩm dữ liệu và vòng đời cần có, bao gồm có lưu bản sao hay chỉ đọc hiện hành.
2. Định danh source product/edition/release và object/interface thực, không lấy database name thay application layer.
3. Tra type và feature; đối chiếu cả source/target, load mode và loại space.
4. Đọc các điều kiện xác thực, feature restrictions và prerequisite của đúng cấu hình dự kiến.
5. Chốt quyền đọc nguồn, quyền lưu và phạm vi consumer; chỉ giữ tham chiếu xác nhận không chứa secret.
6. Chuẩn bị fixture/expected và ca biên trước khi xem kết quả quan sát.
7. Sau khi được phép thử, giữ validation đúng feature cùng kết quả object/khóa/amount và mốc dữ liệu.
8. Ghi quyết định chấp nhận, bác hoặc chưa đủ bằng chứng cho từng cửa, không gộp thành một câu “kết nối OK”.

```mermaid
flowchart TD
    A["Chốt sản phẩm và vòng đời dữ liệu"] --> B["Xác định nguồn, release và interface"]
    B --> C["Tra type, feature, chiều và loại space"]
    C --> D{"Tổ hợp có căn cứ đúng điều kiện?"}
    D -->|Chưa| E["Giữ chưa xác minh và giao chủ xác nhận"]
    D -->|Không| F["Bác ứng viên cho hợp đồng hiện tại"]
    D -->|Có| G["Chốt identity và kiến trúc được duyệt"]
    G --> H["Thử mẫu nhỏ khi được phép"]
    H --> I["So khóa, amount, quyền và trạng thái thay đổi"]
    I --> J{"Đủ bằng chứng mọi cửa bắt buộc?"}
    J -->|Chưa| E
    J -->|Có| K["Ghi kết luận giới hạn cùng owner vận hành"]
```

### 9.2. Mẫu kết luận đã điền

```text
DECISION_ID: CONN-01/A-v1
Nhu cầu: bản dữ liệu hiện hành tại đích, nạp đầu + thay đổi.
Ưu tiên: SAP S/4HANA On-Premise / replication flows / Initial and Delta.
Đích dự kiến: standard space FIN_INBOUND, local table.
Lý do: đúng lớp nguồn ứng dụng và vòng đời yêu cầu; không thay object bằng bảng DB.
Hợp đồng dữ liệu: DOC_NET_V1, client100/0L/FY2026/011/POSTED, U_A/U_AB riêng.
Kỳ vọng S1 U_A: 6 dòng/5 chứng từ, 1200 USD và 300 EUR.
Kỳ vọng S2 U_A: 6 dòng/5 chứng từ, 1420 USD và 300 EUR.
Ngoại lệ còn mở: release/object eligibility, target mode, prerequisite,
identity, validation feature, runtime dữ liệu và hiệu năng chưa được xác nhận.
Quyết định: đồng ý hướng thẩm định có điều kiện; chưa cho rằng tenant đã đạt.
Không làm: dùng credential rộng hơn, bỏ kiểm quyền, append hai snapshot,
hoặc đổi feature mà vẫn giữ nguyên biên bản cũ.
Thử lại khi: chủ nguồn/quản trị xác nhận các cửa còn thiếu và có kế hoạch PoC duyệt.
```

Phiếu trên đủ để biết việc còn thiếu, chưa đủ để tự tạo connection hoặc thực thi flow. Người nhận không cần mật khẩu trong phiếu; họ cần owner, điều kiện áp dụng và tham chiếu bằng chứng đúng phiên bản.

### 9.3. Ma trận ca kiểm tối thiểu của hợp đồng

| ID | Ca độc lập | Kỳ vọng để quyết định |
|---|---|---|
| C01 | Chỉ biết “SAP chạy trên HANA” | Chưa đủ phân loại; hỏi lớp nguồn/object/interface đã được inventory xác nhận |
| C02 | Chọn remote table trong file space từ một ô yes chung | Rà lại theo loại space và feature; không chấp nhận suy diễn |
| C03 | A có căn cứ type nhưng chưa rõ release/security prerequisites | Giữ chưa xác minh G2, không báo sẵn sàng |
| C04 | Generic OData được đề nghị cho replication flow Initial and Delta | Bác tổ hợp feature của đề xuất, không suy từ JSON/OData ra CDC |
| C05 | Nguồn U_A/S1 đúng | Đủ R01–R06, 6 dòng/5 chứng từ, USD1200/EUR300, mỗi khóa một lần |
| C06 | Mất R04 bằng 0 | Từ chối độ phủ dù tổng không đổi |
| C07 | R01 +10 USD và R02 -10 USD | Signed delta USD 0 nhưng absolute delta 20 USD; từ chối chi tiết |
| C08 | Thêm R08/R10 của B200 vào U_A | Tổng USD không đổi, extra hai khóa; từ chối phạm vi |
| C09 | Replay R02 | Khóa trùng; không chạy phép so cặp dòng như thể unique |
| C10 | R02 NULL amount | Giữ cờ thiếu, tổng USD được duyệt NULL; không điền 0 |
| C11 | R06 đổi USD thành EUR | Thuộc tính sai; không bù trừ delta chéo currency |
| C12 | U_A/S2 đúng | Thay R02, bỏ R03, thêm R17; USD1420/EUR300 và sáu khóa đúng |
| C13 | Quên delete ở S2 | USD1320 và extra R03; từ chối trạng thái hiện hành |
| C14 | Append snapshot S1/S2 | 12 dòng/7 khóa, duplicates; từ chối cách nạp |
| C15 | 09:30 vẫn thấy S1 | Tuổi nguồn 30 phút, không đạt ngưỡng hiện hành 20 phút |
| C16 | Validate feature khác hoặc chỉ có ảnh tổng | Chưa đủ bằng chứng cho feature/object/danh tính mục tiêu |

## Lỗi thường gặp và cách sửa

| Cách làm hoặc dấu hiệu | Vì sao gây sai | Cách xử lý đúng phạm vi |
|---|---|---|
| Chọn HANA vì hệ ứng dụng dùng HANA | Nhầm database với lớp giao diện ứng dụng; có thể bỏ semantics hoặc scope | Chốt object/interface, so với hợp đồng và chọn type theo nhu cầu thực |
| Mọi connection có chữ SAP đều thay nhau | Các type hỗ trợ feature và điều kiện khác nhau; thay lẫn có thể chọn sai đường nạp hoặc mất ngữ nghĩa cần dùng | Tra đúng hàng và đọc trang loại cụ thể |
| Cột replication flow là yes nên chắc có delta | Thiếu chiều, source object, mode và đích nên có thể chỉ nạp được trạng thái đầu hoặc chọn đích không tương thích | Kiểm source–target–mode cùng prerequisites của object |
| Dùng OData như từ đồng nghĩa của CDC | Giao thức trả dữ liệu không tạo feature hoặc vòng đời đích | Thẩm định lại tổ hợp; chỉ đổi hợp đồng nếu bên nghiệp vụ chấp thuận |
| Có remote table là có lịch sử tại đích | Federation hiện hành không tự tạo snapshot được quản trị | Ghi yêu cầu lưu/tái lập riêng và chọn đường hỗ trợ |
| Ghi release lớn nhưng không có xác nhận chi tiết | Prerequisite phụ thuộc release, object và điều kiện đã áp dụng; một số phiên bản hoặc object có thể chưa đủ điều kiện cho feature | Giao quản trị nguồn xác nhận, chưa có thì giữ chưa xác minh |
| Đổi authentication sau khi chốt feature mà không rà lại | Một số điều kiện xác thực làm thay đổi tập feature sử dụng được | Kiểm lại trang type và validation cho cấu hình hiệu lực |
| Dùng Cloud Connector và DP Agent như cùng công nghệ | Yêu cầu phụ thuộc type/feature; sơ đồ có thể sai đường | Gắn thành phần vào đúng scenario được tài liệu mô tả |
| Một lần validate thành công được coi là nghiệm thu | Chưa chứng minh object, khóa, semantics, quyền hoặc thay đổi | Tách bằng chứng connection/feature/object/data/lifecycle |
| Chỉ so tổng ròng | Dòng 0, extra bù trừ hoặc sai chi tiết có thể không đổi tổng | So tập khóa hai chiều, tần suất, attributes và delta theo currency |
| Gộp S1 và S2 để không mất dòng | Giữ cả phiên bản cũ và mới, không xử lý delete/update | Xác định trạng thái cần nhận, tái lập theo cơ chế được hỗ trợ |
| Dùng tài khoản rộng để số khớp rồi lọc report | Kiểm sai persona và có thể tạo bản dữ liệu vượt phạm vi được duyệt | Giữ ma trận ingestion/lưu/consumer riêng, dừng nếu vượt scope |
| Tăng timeout để che mọi lỗi | Không sửa type sai, quyền sai hoặc object chưa đủ điều kiện | Phân loại cửa lỗi, chuyển owner; không gây tải bằng retry vô hạn |
| Đổi nhãn thời gian refresh thay mốc nguồn | Biến dữ liệu cũ thành có vẻ mới mà không đổi nội dung | Ghi SOURCE_AS_OF của bản quan sát, last accepted load và lần thử riêng |

## Bài thực hành

Mỗi bài bắt đầu lại từ fixture gốc hoặc biến thể được chỉ định; không cộng dồn các lỗi. Trả lời bằng quyết định, bằng chứng cần có và giới hạn, không đề nghị thao tác SAP thật.

### Bài 1. Hai đề xuất đều “kết nối được”

Case CONN-01 cần bản nạp đầu và cập nhật/xóa/thêm. Đề xuất X là remote tables federation từ S/4HANA on-premise, Y là replication flows Initial and Delta cùng loại nguồn. Cả hai chưa có kết quả tenant. Chọn hướng ưu tiên và nêu ít nhất bốn cửa chưa thể đánh dấu đạt. Nếu nghiệp vụ bỏ yêu cầu lưu tại đích, kết luận nào phải xét lại?

### Bài 2. Lựa chọn sai lớp

Một nhóm thay Z_CONN_DOC_V1 bằng một view database qua SAP HANA connection. View có các cột DOC và AMOUNT, nhưng chưa biết nó lọc POSTED hay giữ số âm. Nhóm nói “type HANA được SAP hỗ trợ nên không cần kiểm nữa”. Viết ba câu phản biện có bằng chứng, đồng thời nêu một tình huống SAP HANA connection vẫn là lựa chọn hợp lệ.

### Bài 3. Chốt số ban đầu

Từ S1 tính U_A và U_AB: số dòng, số chứng từ, tổng theo currency. Riêng USD của U_AB tính thêm tổng dương, tổng âm và trị tuyệt đối. Giải thích vì sao bỏ R04 không đổi tổng nhưng làm bằng chứng nghiệm thu sai.

### Bài 4. Tổng giống nhau nhưng quyền khác nhau

Observed của U_A chứa R01–R06 cùng R08/R10. Trong ca độc lập khác, observed chỉ có R01–R06 nhưng R01 tăng 10 USD và R02 giảm 10 USD. Hãy so hai ca: dòng/khóa nào sai, tổng nào vẫn khớp, signed/absolute delta nào hữu ích? Có được lọc observed về A100 trước so để kết luận đạt không?

### Bài 5. Có initial, chưa biết delta

Nguồn đã được nạp S1. Tại S2, R02 đổi thành 240, R03 bị xóa và R17 thêm 80 USD. Tính số U_A/S2; sau đó tính trường hợp áp update/insert nhưng không xóa R03 và trường hợp append toàn bộ hai snapshot. Nêu những bằng chứng ngoài số học còn thiếu trước khi xác nhận mode Initial and Delta của đường thật.

### Bài 6. Ma trận đúng, cấu hình khác

Một phiếu có tài liệu type đúng, nhưng sau đó đổi loại space và đổi phương án authentication. Người thực hiện giữ ảnh validation cũ để tiết kiệm thời gian. Hãy nêu những phần của tổ hợp phải tra lại và vì sao không thể dùng “connection trước đó đã valid” để chấp nhận cấu hình mới.

### Bài 7. Hai đồng hồ

Tại 09:30+07, A hiển thị S1 có mốc nguồn 09:00, job gần nhất kết thúc 09:29; B hiển thị S2 có mốc nguồn 09:20, job kết thúc 09:25. Tính tuổi nguồn theo ngưỡng case, viết kết luận độ mới và giới hạn của kết luận đó đối với toàn bộ connection.

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–7</summary>

**Bài 1.** Ưu tiên thẩm định Y vì khớp vòng đời bản nạp và thay đổi; không gọi Y đã triển khai hoặc đã đạt. Ít nhất G2 release/object, G3 đích/load mode, G4 mạng/identity, G5 dữ liệu/quyền và G6 vận hành vẫn chưa có runtime. X phù hợp hơn với câu hỏi đọc hiện hành; bỏ yêu cầu lưu đích làm hợp đồng thay đổi nên phải so lại tiêu chí, không giữ nguyên quyết định cũ chỉ vì đã chọn Y.

**Bài 2.** Tài liệu type HANA chỉ xác nhận năng lực của họ connection theo điều kiện, không xác nhận view là giao diện thay thế của DOC_NET_V1. Cần grain, khóa, state, sign, currency, phạm vi và danh tính; tên hai cột chưa đủ. Chưa xác minh semantics thì không nhận nguồn thay thế. Nếu yêu cầu thực sự là database view được chủ dữ liệu phê duyệt với hợp đồng và feature phù hợp, SAP HANA connection có thể đúng; không bác nó chỉ vì không mang tên S/4HANA.

**Bài 3.** U_A là R01–R06, sáu dòng/năm chứng từ, USD1200 và EUR300. U_AB mười dòng/chín chứng từ, USD1800 và EUR450. USD U_AB có tám dòng/bảy chứng từ; dương1950, âm-150, tuyệt đối2100. R04 có giá trị0 nhưng có khóa D102/001; bỏ nó làm U_A còn năm dòng/bốn chứng từ. Tổng đúng không cứu độ phủ sai.

**Bài 4.** Ca đầu có tám dòng và extra R08/R10 thuộc B200; net USD vẫn1200 vì -50+50=0. Đó là lỗi phạm vi theo kỳ vọng U_A, không chỉ là một lỗi total. Ca hai đủ sáu khóa nhưng hai amount lệch; signed delta USD0, absolute delta20. Không cộng hay bỏ qua hai delta. Không lọc observed trước so vì sẽ che chính dữ liệu thừa cần phát hiện; trong hệ thật dừng đọc thêm, giữ bằng chứng tối thiểu và chuyển đầu mối.

**Bài 5.** S2 U_A giữ sáu dòng/năm chứng từ nhưng USD1420/EUR300. Quên delete giữ R03 làm bảy dòng/sáu chứng từ và USD1320/EUR300. Append hai snapshot thành12 dòng/7 khóa, USD2620/EUR600, khóa lặp làm phép so theo cặp không hợp lệ. Ngoài số còn cần xác nhận type/feature/config hiệu lực, object/mode đủ điều kiện, validation, danh tính/đích, checkpoint và kết quả thử update/delete/insert/retry được phê duyệt; fixture không kiểm chúng.

**Bài 6.** Rà storage type, feature có còn hỗ trợ, nguồn/đích/load mode và restrictions của authentication, prerequisite và danh tính hiệu lực. Validation cũ thuộc tổ hợp cũ, không chứng minh đường mới. Ghi cấu hình mới ở trạng thái chưa xác minh và chỉ thu bằng chứng mới khi có kế hoạch được duyệt; không đổi bảo vệ để ép qua lỗi.

**Bài 7.** A có tuổi nguồn30 phút nên không đạt20 phút dù job kết thúc cách một phút. B có tuổi nguồn10 phút nên đạt riêng cửa độ mới tại09:30 của case. Cả hai kết luận chưa chứng minh đúng khóa, amount, quyền, tương thích feature hay hiệu năng sản xuất; phải đi cùng các cửa khác và đúng bản quan sát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “S/4HANA chạy trên HANA” chưa xác định được connection thích hợp?
2. Hai đầu của replication flow phải thống nhất điều gì ngoài tên sản phẩm?
3. Tại sao hỗ trợ một connection trong file space không có nghĩa remote tables cũng dùng được ở đó?
4. Initial Only và Delta Only khác nhau ở dữ liệu đã có trước khi bắt đầu thế nào?
5. Validation đúng feature có đủ chứng minh amount và danh tính người xem không?
6. Vì sao currency không được thêm tùy tiện vào khóa để khiến dòng đổi currency thành một “dòng mới”?
7. Oracle tính đúng S1/S2 chứng minh được và không chứng minh được phần nào của hồ sơ lựa chọn?

<details>
<summary>Gợi ý trả lời tự kiểm</summary>

1. Phải biết lớp ứng dụng/database/mô hình, release, object/interface và vòng đời cần dùng; nhãn database không thay ngữ nghĩa ứng dụng.
2. Feature, chiều, load type, loại object và đích phù hợp cùng các điều kiện của hai phía; có tên trong cột source không suy có trong target.
3. File space có tập connection và feature riêng; phải đọc ghi chú loại space, không suy từ ô yes của cột availability.
4. Initial Only nhận trạng thái ban đầu rồi kết thúc; Delta Only bỏ qua dữ liệu có trước mốc bắt đầu và theo các thay đổi sau đó theo cơ chế hỗ trợ. Không tự điền được trạng thái cũ vào đích rỗng.
5. Không. Nó là một lớp bằng chứng kỹ thuật của feature trong cấu hình đó; dữ liệu, identity và scope cần kết quả quan sát riêng.
6. Hợp đồng fixture định danh dòng bằng khóa không gồm currency. Chuyển USD sang EUR của cùng dòng là thay thuộc tính cần phát hiện; thay khóa sau khi thấy lỗi sẽ che sai lệch. Nguồn khác phải định nghĩa khóa theo grain thật trước đối chiếu.
7. Chứng minh số học, tập khóa và các tình huống giả lập theo code/bảng đã công bố. Không chứng minh support package, feature hiệu lực, quyền, network, runtime CDC, tải, độ trễ hoặc tenant đã được triển khai.

</details>

## Checklist nghiệm thu hồ sơ chọn connection

- [ ] Hồ sơ định danh đúng nguồn/product/edition/release và object/interface; không lấy database name thay lớp ứng dụng.
- [ ] Type, feature, chiều source/target, load mode, loại space và đích được ghi cùng điều kiện tài liệu áp dụng.
- [ ] Source và target cùng hỗ trợ load type cần dùng; chưa có xác nhận object eligibility thì G2 còn chưa xác minh.
- [ ] Cấu hình authentication và thành phần kết nối có tham chiếu xác nhận đúng feature; không dùng ảnh validation của cấu hình cũ.
- [ ] Quyền ingestion, quyền lưu bản sao và target persona được duyệt riêng; không có secret trong phiếu.
- [ ] DOC_NET_V1 giữ đủ bảy thành phần khóa dòng; period/state/currency được đối chiếu như thuộc tính theo hợp đồng fixture.
- [ ] U_A/S1 đúng 6 dòng/5 chứng từ, 1200 USD/300 EUR; U_AB/S1 đúng 10/9, 1800 USD/450 EUR.
- [ ] R04 bằng 0 vẫn có mặt; các ca thiếu/thừa/trùng, NULL, đổi currency và bù trừ bị phát hiện trước khi chấp nhận tổng.
- [ ] S2 phản ánh đúng update R02, delete R03 và insert R17; không append hai snapshot hoặc giữ khóa cũ để làm đẹp độ phủ.
- [ ] Delta có dấu và trị tuyệt đối giữ riêng theo currency; không lọc observed về expected để che dữ liệu ngoài phạm vi.
- [ ] SOURCE_AS_OF gắn với đúng bản đang xem và timezone; tuổi 30/10 phút tại 09:30 được phân loại riêng với giờ job kết thúc.
- [ ] G1–G6 tách tài liệu, fixture và runtime; phiếu có owner/ngoại lệ/điều kiện thử lại, chưa chạy không ghi tenant PASS.

## 10. Hồ sơ tối thiểu mang sang bước chuẩn bị kết nối

Một gói bàn giao đủ dùng cho bước tiếp theo nên chứa phiếu CONN-01 có phiên bản, tài liệu đã tra gắn với điều kiện, nguồn/object/interface do owner xác nhận, schema và khóa, ma trận ingestion–lưu–consumer, kỳ vọng S1/S2, danh sách cửa chưa đạt cùng người xử lý. Không đính kèm bí mật hoặc toàn bộ log nguồn ngoài phạm vi người nhận.

Khi source release, object, authentication, space type, load mode hoặc đích thay đổi, mở lại đúng những cửa bị ảnh hưởng. Khi chỉ thay tên hiển thị, vẫn giữ locator và version để không so nhầm cấu hình. Một lựa chọn tốt là lựa chọn có thể bị bác bằng bằng chứng cụ thể, chứ không phải lựa chọn khó kiểm vì chỉ ghi “SAP connector”.

Điểm kết của bài là: **đã chọn một hướng thẩm định có lý do và một bộ bằng chứng phải thu**, không phải đã hoàn thành tích hợp. Giữ rõ ranh giới ấy giúp bước cấu hình, kiểm thử và đối chiếu phía sau không kế thừa một chữ “OK” thiếu nghĩa.

## Tài liệu tham khảo

Các tài liệu dưới đây là nguồn SAP chính thức được tra cứu cho hành vi sản phẩm; trang SAP-docs là bản tài liệu do SAP công bố trên GitHub. Các trang Help tương tác không trả đầy đủ văn bản được đối chiếu bằng bản SAP-docs hoặc chỉ mục SAP chính thức. Fixture CONN-01, mã hệ thống/object/persona, ngưỡng20 phút, ma trận cổng và ví dụ lựa chọn do bài học xây dựng, không phải thông số hoặc chứng nhận của SAP. Khi áp dụng phải tra đúng release và cấu hình thực tế; không lấy link “latest” làm bằng chứng vĩnh viễn.

1. [SAP Learning — Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91): bối cảnh connection theo space và phân biệt các nhóm tính năng.
2. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US): điểm tra feature theo scenario, không suy mọi connection có cùng năng lực.
3. [SAP-docs — Connection Types Delivered by SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/connection-types-delivered-by-sap-9456242.md): ma trận loại connection, feature, chiều và giới hạn theo loại space.
4. [SAP-docs — Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): load types và khả năng của cả source/target; đọc cùng điều kiện object và cấu hình đích.
5. [SAP-docs — SAP S/4HANA On-Premise Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-s-4hana-on-premise-connections-a49a1e3.md): phân biệt các đường ứng dụng theo feature, interface và restrictions.
6. [SAP-docs — SAP S/4HANA Cloud Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-s-4hana-cloud-connections-a98e5ff.md): tra loại Cloud riêng, không sao chép cấu hình hoặc điều kiện on-premise.
7. [SAP-docs — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md): điều kiện release/security và phân loại nguồn ABAP.
8. [SAP-docs — SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md): khác biệt on-premise/cloud và prerequisite theo feature, gồm điều kiện model import tương ứng.
9. [SAP-docs — SAP BW/4HANA Model Transfer Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-bw-4hana-model-transfer-connections-1caba95.md): mục tiêu nhập mô hình analytic query và các đối tượng hỗ trợ.
10. [SAP-docs — Generic OData Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/generic-odata-connections-5d36f1a.md): feature remote tables/data flows, phiên bản và prerequisite theo cấu hình.
11. [SAP Help — Preparing Connectivity for Connections](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/bffbd58c15784a62af0520f171018ded.html): chuẩn bị kỹ thuật theo type/feature do quản trị thực hiện; hồ sơ bài chỉ giữ tham chiếu, không thao tác hệ thật.
